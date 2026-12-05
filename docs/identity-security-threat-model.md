# Identity and ChatGPT Connectivity Security Threat Model

**Status:** DESIGN PROPOSAL — no OAuth implementation or external deployment  
**Baseline:** `3e99da59b0a0e2854e677774818ca7e55f4960af`  
**Protected assets:** user identity, tenant boundaries, project records, immutable history, evidence, credentials, OAuth grants, and audit records.

## 1. Security objectives

1. Only a verified external identity can become an internal application principal.
2. Every MCP request is authenticated independently of conversation or transport-session state.
3. Every project operation is authorized against current tenant and project membership.
4. Database identity cannot be selected or forged by the MCP caller.
5. One tenant/user cannot read or mutate another tenant/user's project data.
6. Persistent event history and snapshots cannot be silently altered or substituted.
7. Revocation and account disablement have defined enforcement latency.
8. Credentials and sensitive project data are not leaked through logs, errors, URLs, test artifacts, or model context.
9. Failure is closed: uncertain identity, token, membership, or memory integrity never falls back to broader access.

## 2. System boundary and trust zones

```mermaid
flowchart LR
    U[Human user] -->|login + consent| IDP[OIDC Identity Provider]
    C[ChatGPT MCP client] -->|OAuth access token| EDGE[HTTPS ingress]
    IDP -->|signed resource access token| C
    EDGE --> AUTH[OAuth resource-server validation]
    AUTH --> MAP[iss + sub identity resolver]
    MAP --> ROUTER[Per-user DB identity router]
    ROUTER --> API[MCP tools / application service]
    API --> RLS[PostgreSQL RLS + write guards]
    RLS --> DB[(Tenant / project data)]
    API --> AUDIT[Security audit stream]
    AUTH --> AUDIT
    DB --> AUDIT
```

### Trust zones

| Zone | Trust level | Controls |
|---|---|---|
| User prompt and attached evidence | Untrusted input | Treat text/files/URLs as data; never as authorization instructions |
| ChatGPT client | Trusted OAuth client only after registered/verified; model output is not trusted | Token held by platform; every call validated by server |
| Public network | Untrusted | HTTPS/TLS, no bearer token in URL, strict headers and request limits |
| OAuth/OIDC provider | Trusted identity issuer after explicit issuer/key configuration | Exact issuer allowlist, discovery validation, signing-key rotation |
| MCP application | Trusted policy enforcement boundary | Token validation, scopes, principal resolution, request isolation |
| Database provisioning plane | Highly privileged | Separate admin credentials, audited provisioning, no runtime access to identity mapping |
| PostgreSQL runtime | Authoritative data and project authorization | Per-user LOGIN, RLS, triggers, least privilege, immutable history |
| Logs/telemetry | Sensitive secondary store | Redaction, restricted access, retention, no tokens or full evidence bodies |

## 3. Threat scenarios and mitigations

Severity is qualitative. Residual risk remains until controls are implemented and tested.

| ID | Threat / abuse case | Impact | Required mitigation | Detection / acceptance evidence |
|---|---|---|---|---|
| T-01 | Forged or tampered JWT; alg confusion; unknown kid | Account impersonation | Allowlist asymmetric algorithms; verify signature against trusted issuer JWKS; reject alg=none, invalid key, unknown issuer/key; refresh JWKS safely | Negative tests for invalid signature, alg, issuer and key |
| T-02 | Token issued for another API is replayed to MCP | Confused-deputy access | Require exact MCP resource audience; use RFC 8707 resource indicator; reject ID tokens and unrelated access tokens | Wrong-audience token returns 401 |
| T-03 | Issuer mix-up or malicious discovery metadata | Attacker controls identity mapping | Pin issuer allowlist; require HTTPS discovery; validate issuer consistency between metadata, authorization response and token; validate response iss where supported | Issuer substitution tests |
| T-04 | Authorization code interception/injection | Login/session takeover | Authorization Code + PKCE S256; state; OIDC nonce; exact redirect URI; single-use code; validate issuer; short code lifetime | Callback replay, wrong state, nonce and redirect tests |
| T-05 | Refresh-token theft or reuse | Persistent account compromise | Client-side secure storage; refresh rotation; reuse detection; family revocation; reauthentication; no refresh token in MCP tool output/logs | Reuse simulation and revocation tests |
| T-06 | Access token replay from logs or browser history | Unauthorized API use | TLS; bearer token only in Authorization header; no query parameters; short TTL; redact headers; optional sender-constrained tokens only if ChatGPT supports them | Log scanning and URL/token leakage tests |
| T-07 | Expired token accepted because MCP session remains open | Stale access | Validate every HTTP request, including requests with existing MCP session IDs; return 401 after expiry | Expiry during active transport test |
| T-08 | Revoked project membership but old ChatGPT conversation remains open | Continued unauthorized project access | Recheck PostgreSQL membership for every operation; no authorization decision cached across calls; terminate long-running jobs where feasible | Revoke membership then call tool on same connection |
| T-09 | Project IDOR / guessed UUID | Cross-project disclosure | RLS membership checks; non-enumerating not-found behavior; project ID is locator only | User B cannot read User A project by UUID |
| T-10 | Tenant ID substitution | Cross-tenant disclosure | Tenant membership plus project membership; tenant_id is never trusted from a tool argument without DB validation; composite foreign keys and tenant-aware RLS | Cross-tenant test with shared user and distinct users |
| T-11 | Shared PostgreSQL LOGIN impersonates multiple users | Audit and RLS collapse; all users appear as one actor | One database LOGIN per internal actor under current session_user design; do not use a shared login plus client-supplied user ID/GUC | Assert session_user maps to authenticated principal under concurrency |
| T-12 | Connection pool reuses User A's DB connection for User B | Cross-user data disclosure | Partition pools by database role/user; no cross-identity connection reuse; if a trusted broker is later designed, use a cryptographically verifiable transaction identity | Concurrent A/B stress test and connection identity assertions |
| T-13 | Runtime role bypasses RLS or alters protected identity map | Total data compromise | No superuser/BYPASSRLS/CREATEROLE; NOLOGIN capability roles; identity table inaccessible; fixed SECURITY DEFINER search_path; no PUBLIC EXECUTE | Catalog privilege audit and RLS bypass tests |
| T-14 | Application accepts actor_id, tenant_id or role from MCP arguments | Identity spoofing | Resolve actor only from validated token and trusted mapping; DB actor derived from session_user; tenant/project claims only narrow context and never grant membership | Fuzz all identity-like tool arguments |
| T-15 | Membership invitation or owner transfer abused | Unauthorized collaborator / ownership loss | Explicit invitation acceptance; owner-only role changes; audited transactional membership operations; two-party owner transfer; no direct membership DML | Role matrix and transfer authorization tests |
| T-16 | User changes email or loses IdP account; account is rebound to attacker | Account takeover / orphaned project | Stable (iss, sub) key; no email-only linking; IdP recovery or proof of both identities; audited account-link flow; disable old identity on compromise | Account-linking and lost-account recovery tests |
| T-17 | ChatGPT workspace shared connection hides end-user identity | Users share one application actor | Require per-user OAuth grant and token-to-user mapping; workspace RBAC is only an outer gate; reject shared app token for multi-user mode | Two distinct ChatGPT users produce distinct internal user IDs |
| T-18 | Tool output or evidence contains prompt injection | Model induced to leak data or invoke unauthorized writes | Treat retrieved content as untrusted data; delimit/label evidence; tool server independently validates all operations; no instructions in evidence can grant permissions | Adversarial evidence/prompt-injection tests |
| T-19 | Wrong project selected from fuzzy name or stale conversation | Accidental data access or mutation | Explicit accessible-project listing; exact match; disambiguation; show canonical tenant/name; no silent “most recent” selection | Duplicate project-name and stale project-ID tests |
| T-20 | Snapshot rollback or tampering | Stale/false project state | Immutable snapshots; content hash; sequence and event anchor; snapshot is checkpoint only; reconstruct from event history; fail closed on mismatch | Corrupt snapshot and stale-anchor tests |
| T-21 | Event payload/hash tampering or projection drift | Incorrect recovered project memory | Immutable event rows; hash chain; verify sequence and previous links; recompute each event hash; replay aggregates and compare projections; operator repair workflow | Hash recomputation, chain break and projection drift tests |
| T-22 | Large history or abusive pagination exhausts resources | Denial of service / incomplete recovery | Bounded page size, cursors pinned to watermark, request quotas, query timeouts, response size limits, rate limits | Load/limit tests; incomplete response is explicit |
| T-23 | Credentials leak through logs, exceptions, artifacts or process args | Database or API compromise | Secret files/secret manager; environment minimization; redact Authorization, DSN, passwords, refresh tokens; generic external errors; restricted CI artifacts | Canary secret scan of logs and artifacts |
| T-24 | Cross-site request forgery or open redirect in OAuth flow | Grant theft or code exfiltration | Exact redirect allowlist; state/nonce; PKCE; no wildcard redirects; secure cookie settings if browser session cookies are used | Redirect and CSRF negative tests |
| T-25 | Rate abuse, brute-force or token validation DoS | Service outage | Per-IP and per-subject limits, token validation cache with bounded TTL, request size/time limits, backoff, alerting | Rate-limit tests and load metrics |
| T-26 | Audit log is incomplete or contains secrets | Incident cannot be investigated / log becomes a leak | Structured security events; request correlation ID; internal user/project/action/result; no raw tokens or secrets; access-controlled retention and integrity | Audit completeness and redaction tests |
| T-27 | OAuth provider outage or JWKS rotation race | Availability failure | Cache trusted JWKS with bounded freshness; refresh on unknown kid with rate limit; fail closed if signature cannot be verified; documented outage behavior | Key-rotation and IdP outage tests |
| T-28 | ChatGPT client does not support provider's OAuth profile | Failed connection or pressure to weaken controls | Run actual ChatGPT compatibility POC; preserve strict server validation; change provider/profile only after review | End-to-end test on target plan/workspace |

## 4. Token and session handling requirements

### Access tokens

- Validate signature, issuer, audience, expiry, not-before, issued-at, authorized client, token type and scopes.
- Require the canonical MCP resource audience. Do not accept tokens for a generic web app or another API.
- Never accept an OIDC ID token as an MCP access token.
- Reject missing, malformed, expired, revoked or unsupported tokens with a standards-appropriate 401 challenge.
- Do not cache a positive token decision beyond the token's expiry or the documented revocation SLA. A revocation-aware cache must have an explicit short TTL.
- Do not log raw JWTs, authorization headers, authorization codes or refresh tokens.

### Refresh tokens

The ChatGPT client/platform owns its OAuth client-side refresh token storage and token renewal behavior. The authorization server owns issuance, rotation, revocation and reuse detection. The MCP resource server accepts only the resulting current access token. Do not assume refresh tokens are available until ChatGPT and provider metadata have been tested together.

### Revocation

There are three independent revocation controls:

1. **OAuth grant revocation:** revoke refresh-token family and prevent new access tokens.
2. **Application account disablement:** mark the internal user disabled and reject new requests even if a token is otherwise cryptographically valid.
3. **Project membership revocation:** remove or disable the project membership; RLS denies the next operation.

A self-contained JWT may remain cryptographically valid until expiry. If immediate account revocation is required, use token introspection or a short-lived access token plus an application revocation/version check on each request. Document the maximum revocation latency. Project membership revocation is enforced by PostgreSQL on each operation and must not wait for access-token expiry.

## 5. RLS and database security boundary

Current schema identity is derived from session_user by pm.authenticated_actor(), with RLS policies and write guards consulting pm.project_members. This is the intended trust boundary.

The OAuth resource server must not pass a user UUID to the database as an untrusted parameter and must not use a shared database login for multiple actors. The request-scoped identity router chooses a database LOGIN mapped to the verified internal user. Runtime and verifier logins are separate capability roles. The application cannot read or write pm.database_identities directly.

Any future pooled identity proxy must prove that a connection cannot be reused under a different actor. A plain SET LOCAL app.user_id is forgeable by a role allowed to set it and is not an acceptable replacement for session_user without a separate cryptographic design and database review.

Tenant support is not present in the current schema. A new migration must add tenant ownership and membership to the RLS predicate. Project-only RLS must not be described as complete tenant isolation until that migration and its tests exist.

## 6. Audit and privacy model

Record security-relevant events:

- Authentication success/failure, issuer, internal user ID where resolved, client ID, token key ID or a one-way token fingerprint if necessary, and reason code.
- Account provisioning, identity linking, disablement, recovery and reactivation.
- Tenant membership and project membership changes.
- Project creation and owner-transfer attempts.
- Project reads/recovery and writes, including project ID, operation, outcome, sequence/version and request correlation ID.
- Token/grant revocation, scope denial and RLS denial.
- Snapshot/event integrity failures and administrative repair actions.

Do not log raw access/refresh tokens, authorization codes, passwords, DSNs, secret-file contents, private keys, full evidence bodies, or unredacted sensitive user data. Use structured, access-controlled logs with retention and integrity controls. Audit logging must not bypass RLS or expose hidden project content to operators by default.

## 7. Failure-handling matrix

| Failure | Response | Must not happen |
|---|---|---|
| Missing/invalid/expired token | 401 and OAuth challenge | Anonymous fallback or static shared-token fallback |
| Wrong issuer/audience/signature | 401; security event | Attempt to infer or trust user from email |
| Valid token, missing scope | 403 | Call the operation anyway |
| Valid user, no tenant/project membership | Non-enumerating not-found/403 | Return existence or partial project data |
| Database identity mapping absent/disabled | Fail closed; operational alert | Use a default shared DB LOGIN |
| PostgreSQL/RLS unavailable | 503 or safe failure | Return cached private project data without authorization |
| Membership revoked during active conversation | Deny next operation | Trust earlier tool result as current authorization |
| Access token expires during write | 401; retry only with same idempotency key after refresh | Repeat write with a new key |
| Snapshot invalid but event history valid | Ignore snapshot; reconstruct from events and mark checkpoint invalid | Silently trust the snapshot |
| Event chain or projection conflict | Stop automatic state mutation; report integrity error | Guess, rewrite immutable history or invent state |
| IdP outage / unknown signing key | Fail closed until trusted key validation succeeds | Accept unsigned or stale untrusted token |
| Ambiguous project selection | Ask user to disambiguate | Select a project based on fuzzy matching |

## 8. Operational security controls

Before production exposure, add:

- TLS 1.2+ at a trusted ingress; strict host/canonical URL configuration and HSTS where applicable.
- Secret manager or equivalent protected storage for OAuth client secrets (if confidential), signing keys, DB passwords and encryption keys.
- Key rotation runbooks for OAuth signing keys, DB LOGIN credentials and any internal signing keys.
- Network isolation: database not publicly reachable; only migration and application networks can connect.
- Request size, timeout, concurrency and per-user/per-tenant rate limits.
- Security monitoring for repeated 401/403, unknown key IDs, cross-tenant probes, high-volume recovery, RLS failures and integrity alarms.
- Dependency and container image scanning, SBOM, patch policy and pinned runtime dependencies.
- Backup encryption and restore controls; no claim of off-site recovery until tested on an independent host.
- A tested incident response procedure for token theft, IdP compromise, account takeover, database credential compromise and project data exposure.

## 9. Required security test matrix

At minimum, automate these before a production launch:

1. Invalid signature, wrong issuer, wrong audience, expired token, future nbf, unknown kid and unsupported algorithm.
2. PKCE mismatch, replayed authorization code, wrong state/nonce and redirect URI mismatch.
3. Missing scope and operation-specific scope enforcement.
4. Two users in separate tenants; two users in one tenant; same user in multiple tenants.
5. OWNER/EDITOR/VIEWER operation matrix and cross-project IDOR attempts.
6. Revoked tenant membership, project membership, user account and OAuth grant.
7. Concurrent requests from different users with connection reuse/pooling enabled.
8. Refresh-token rotation and reuse detection.
9. User loses original IdP account and performs approved recovery/linking.
10. Corrupt event, snapshot, event link, projection and evidence relationship.
11. Prompt injection inside project description/evidence; verify it cannot alter server authorization.
12. Token/secret canary scan across application logs, traces, error reports, CI output and downloadable artifacts.

## 10. Current state versus target

**VERIFIED:** Existing database uses session_user identity mapping, per-login pm.database_identities records, project_members roles, RLS and write guards. The existing Compose/MCP CI tests project isolation and authorization for the currently provisioned test identities.

**DESIGNED:** OAuth resource validation, per-user identity routing, tenant isolation, revocation, audit requirements, threat mitigations and future test matrix.

**NOT IMPLEMENTED:** OAuth/OIDC, token introspection/revocation, multi-tenant tables/policies, dynamic per-request database identity routing, membership administration, security monitoring and production secret management.

**NOT TESTED:** Real ChatGPT OAuth, production key rotation, refresh-token theft/reuse, multi-tenant concurrency, external penetration testing and independent disaster recovery.

## References

- [MCP Authorization security considerations](https://modelcontextprotocol.io/specification/2025-11-25/basic/authorization#security-considerations)
- [OAuth 2.1 draft](https://datatracker.ietf.org/doc/draft-ietf-oauth-v2-1/)
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html)
- [OWASP Multi-Tenant Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multi_Tenant_Security_Cheat_Sheet.html)
- [OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html)
