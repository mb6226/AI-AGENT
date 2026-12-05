# M0 — OAuth Resource-Server Token Contract

**Status:** RECOMMENDED DESIGN — not implemented or approved  
**Baseline:** `b315b4c8e5df96c9772d826e5f0008851996bea9`  
**Purpose:** Provider-neutral contract for a future ChatGPT-to-MCP OAuth resource server.

## 1. Context and governing principles

The current MCP server accepts one deployment-scoped static bearer secret. It does not validate OAuth/OIDC tokens. The future resource server must accept only an access token issued by the selected authorization server for this exact MCP resource.

**Security invariants**
- An OIDC ID token is never an MCP API bearer token.
- A valid token authenticates a principal; it does not grant access to every tenant or project.
- Identity is keyed by exact `(iss, sub)`, not email, display name, ChatGPT account ID, conversation ID, MCP session ID or client ID.
- Authorization is the intersection of token scope, enabled internal user, active tenant membership, project membership/role and database policy.
- Never accept `user_id`, database role, tenant membership or actor identity from an untrusted request header or MCP tool argument.
- Reject ambiguous, malformed, unsigned, wrongly signed, expired, wrong-issuer or wrong-audience tokens. Fail closed.

## 2. Canonical resource and discovery contract

**RECOMMENDED canonical resource URI (UNRESOLVED pending DNS/deployment choice):**
`https://<approved-host>/mcp`

The value must be stable, HTTPS, canonical and byte-for-byte consistent across:
- MCP Protected Resource Metadata `resource`.
- OAuth authorization request `resource` (RFC 8707).
- OAuth token request `resource`.
- Access-token audience contract.
- Resource-server validator configuration.

Do not deploy or register a hostname during M0. Do not use localhost, a tunnel URL that changes, a GitHub URL, or a ChatGPT conversation identifier as the production resource.

**Protected Resource Metadata (RFC 9728) — future shape**
```json
{
  "resource": "https://<approved-host>/mcp",
  "authorization_servers": ["<exact-issuer>"],
  "scopes_supported": [
    "project:read",
    "project:write",
    "project:admin",
    "evidence:verify"
  ],
  "resource_documentation": "https://<approved-host>/docs/mcp"
}
```

The exact well-known URL depends on resource path and MCP SDK behavior. Publish the RFC 9728 metadata at the path ChatGPT actually discovers and advertise it through the 401 `WWW-Authenticate: Bearer resource_metadata="..."` challenge. Do not guess path resolution: test the actual endpoint path (the app's current MCP route is `/mcp/`) against the selected OpenAI client.

**Authorization Server Metadata**
- Publish RFC 8414 OAuth AS metadata and/or OIDC Discovery at the exact issuer.
- Advertise `authorization_endpoint`, `token_endpoint`, `jwks_uri`, `response_types_supported`, `grant_types_supported`, `code_challenge_methods_supported` including `S256`, and `token_endpoint_auth_methods_supported`.
- Advertise `registration_endpoint` only if DCR is actually enabled and safe.
- Advertise `client_id_metadata_document_supported: true` only if CIMD is implemented and tested.
- Advertise `authorization_response_iss_parameter_supported: true` only if every success and error authorization response includes the exact issuer string.
- Never publish metadata that claims unsupported capabilities.

## 3. Client registration and browser flow

**RECOMMENDED:** Prefer ChatGPT's supported CIMD path when the selected AS supports it and its OpenAI metadata document is verified. Otherwise use a tightly controlled DCR path or a pre-registered client if the current ChatGPT UI supports it. The selected mode remains UNRESOLVED until target-workspace testing.

Future authorization sequence:
1. ChatGPT requests MCP resource metadata.
2. ChatGPT discovers the AS using the returned issuer and AS metadata.
3. ChatGPT identifies/registers its OAuth client using the supported CIMD, DCR or pre-registration mode.
4. ChatGPT redirects the user's browser to the AS with `response_type=code`, exact registered `redirect_uri`, `state`, PKCE `code_challenge_method=S256`, `code_challenge`, requested scopes, and canonical `resource`.
5. AS authenticates user, obtains consent as configured and returns one-time code, state and RFC 9207 `iss` if advertised.
6. ChatGPT validates state and issuer response, then redeems code with original PKCE verifier, same redirect URI and same `resource`.
7. AS returns a short-lived access token. Refresh token is returned only if AS policy and client support it.
8. ChatGPT sends `Authorization: Bearer <access_token>` to every MCP HTTP request.

**Redirect URIs:** Must be copied exactly from the actual ChatGPT connection UI/metadata and allowlisted without wildcards. OpenAI currently documents a stable callback `https://chatgpt.com/connector_platform_oauth_redirect` when RFC 9207 issuer identification is correctly advertised and returned; otherwise it may use callback-ID-specific `https://chatgpt.com/connector/oauth/{callback_id}`. Do not hard-code either until the actual connection management UI gives the callback for the target surface.

## 4. Access-token profile

**RECOMMENDED token format:** signed JWT access token, asymmetric signature (initial allowlist `RS256` or `ES256`, exact provider support to be selected). Opaque tokens are acceptable only if authenticated RFC 7662 introspection returns authoritative `iss`, `sub`, audience/resource, client and scope information on every request or through a carefully bounded cache.

Required claims/semantics:

| Claim / property | Requirement |
|---|---|
| `iss` | Exact configured issuer string; no normalization or wildcard issuer matching |
| `sub` | Stable, non-empty external subject from the trusted AS; exact lookup key paired with `iss` |
| `aud` | Must include only/at least the canonical MCP resource audience according to an explicitly approved single-resource policy; reject tokens for unrelated APIs |
| `exp` | Required; token expired at current time plus configured clock skew is rejected |
| `iat` | Required; reject implausibly future-issued tokens; maximum token age bounded by approved TTL |
| `nbf` | Validate if present |
| `jti` | Recommended for audit/replay detection and incident correlation; do not log raw bearer token |
| `scope` or `scp` | Must include operation scope; exact claim mapping documented per provider |
| `azp` or `client_id` | Validate against the approved ChatGPT OAuth client identity where the provider exposes it; do not confuse client identity with user identity |
| `typ` | Enforce provider's documented access-token type/profile; reject ID tokens and ambiguous JWT types |
| tenant claim | Optional signed hint only; database tenant membership remains authoritative |

**Critical provider-specific mapping:** The AS must actually bind the RFC 8707 `resource` to the access token. A custom API audience field set in an admin UI is acceptable only if the OpenAI client's `resource` request selects that exact resource. A token containing only a generic provider/project audience is insufficient for the preferred strict contract.

Do not accept identity from email, `preferred_username`, an unsigned header, ID token, UserInfo response supplied by client, or the `client_id`.

## 5. Scope contract

| Scope | Intended capability | Still requires |
|---|---|---|
| `project:read` | Read project overview, memory and recovery | Active user + tenant and project membership (OWNER/EDITOR/VIEWER) |
| `project:write` | Create/update project records and tasks | Active tenant membership + project OWNER/EDITOR + operation guards |
| `project:admin` | Manage project membership and ownership lifecycle | Tenant/project admin policy, audited operation and explicit confirmation |
| `evidence:verify` | Invoke evidence verification | Explicit verifier entitlement, project membership and dedicated verifier DB identity |

Scopes are coarse API capability ceilings. They are not database roles and do not imply tenant or project access. Default-deny unknown scopes. Do not infer that every token must contain all scopes; request only scopes needed by the connected tools.

## 6. Token lifetime, refresh and revocation

**RECOMMENDED target:** access token 5–10 minutes, subject to provider and ChatGPT behavior. This is a proposed security target, not a confirmed ChatGPT requirement.

- Ask for `offline_access` only if the AS advertises it and ChatGPT's current client supports refresh-token handling.
- Require refresh-token rotation, reuse detection and family revocation where provider supports them.
- ChatGPT is responsible for client-side token storage and whatever refresh behavior its product supports; the AS is responsible for issuance, rotation and grant revocation; the MCP server is responsible for validating each presented access token.
- Never assume ChatGPT will retain or refresh a refresh token. OpenAI's Help Center instructs operators to configure `offline_access` and warns that connectivity may be lost if refresh tokens are not issued. Actual behavior remains NOT TESTED.
- On expired access token: return 401 with correct resource metadata challenge; do not accept stale tokens or fall back to static bearer.
- On invalid signature, issuer, audience, type or time: 401.
- On valid token with insufficient scope: 403.
- On disabled internal user, revoked tenant/project membership or account hold: deny in application/database authorization, regardless of JWT expiry.
- JWT access tokens may remain valid until `exp` even after refresh grant revocation. User disablement must be enforced locally on each request; keep access-token TTL short. A revocation/version cache may be added only with a defined freshness SLA.
- Retry writes after reauthentication only with idempotency keys and explicit outcome resolution.

## 7. Validation algorithm

For every MCP HTTP request, before invoking a tool:
1. Parse exactly one Bearer credential; reject duplicate/ambiguous Authorization headers and malformed schemes.
2. Select trusted issuer from server configuration/discovery, not from arbitrary unverified token claims.
3. Validate signature against cached JWKS for that issuer using an explicit asymmetric algorithm allowlist; refresh keys safely on unknown `kid`, with rate limits.
4. Validate exact `iss`, canonical `aud`, `exp`, `iat`, `nbf`, token type and allowed client identity.
5. Validate requested operation scope.
6. Extract trusted `sub`; resolve exact `(iss, sub)` to one enabled internal user UUID.
7. Resolve explicit tenant/project context only as a requested resource selector; query database to prove membership. Do not treat a signed tenant hint as authorization.
8. Resolve the matching PostgreSQL identity capability and open/use a connection whose `session_user` maps to the same internal user.
9. Execute under existing and future tenant-aware RLS and operation-level guards.
10. Audit action, internal user ID, tenant/project IDs, client ID, token `jti` hash (optional), correlation ID and outcome. Never log access/refresh tokens, codes, client secrets or raw authorization headers.

Any failure at steps 1–8 is fail-closed. No database transaction should run before the principal and matching database identity are established.

## 8. Error and challenge behavior

- Missing/invalid token: HTTP 401, `WWW-Authenticate: Bearer resource_metadata="<exact-metadata-url>"`.
- Valid token, missing scope: HTTP 403, `insufficient_scope` where supported.
- Valid user but unauthorized project: non-enumerating 404 or 403 per approved API policy; do not leak project existence.
- Database identity mismatch, unmapped role, disabled user, or RLS denial: deny and emit security audit event; do not retry using a shared role.
- Metadata and health endpoints may be public only when deliberately scoped; health readiness must not expose sensitive database details.

## 9. Unresolved contract items

- Final resource URI and well-known metadata path.
- Provider-specific claim names and exact access-token profile.
- Whether ChatGPT uses CIMD, DCR or a pre-registered OAuth client for this connection.
- Whether ChatGPT requests and retains refresh tokens and how it handles rotation/reuse.
- Whether Auth0 issuer-bound authorization responses meet OpenAI's current exact RFC 9207 requirement.
- Token TTL and maximum acceptable revocation latency.
- Client ID allowlist and multi-workspace/multi-ChatGPT-user behavior.
- Whether token introspection is required for selected risk class.

## 10. References

- [OpenAI MCP authentication requirements](https://developers.openai.com/plugins/build/auth)
- [OpenAI custom MCP connection and refresh-token guidance](https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt)
- [MCP Authorization specification](https://modelcontextprotocol.io/specification/2025-11-25/basic/authorization)
- [RFC 9728 — Protected Resource Metadata](https://www.rfc-editor.org/rfc/rfc9728)
- [RFC 8414 — Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414)
- [RFC 8707 — Resource Indicators](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9207 — Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207)
- [RFC 7636 — PKCE](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 7662 — Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
