# Production Identity and Authorization Architecture

**Status:** DESIGN PROPOSAL — not implemented  
**Baseline:** `3e99da59b0a0e2854e677774818ca7e55f4960af`  
**Scope:** Multi-user identity, tenant isolation, project membership, OAuth/OIDC, and PostgreSQL identity propagation. No provider, hosting platform, or OAuth client has been selected.

## 1. Executive decision

Use an external OpenID Connect identity provider (IdP) as the human authentication authority and an OAuth authorization server (AS) that issues short-lived access tokens specifically for the AI Project Manager MCP resource. The AS may be the same product as the IdP, or a dedicated authorization broker federating to it. Do not treat an OIDC ID token as an API access token.

The MCP application is a resource server. It validates every incoming access token, resolves the verified external identity to an internal application user, and performs project authorization against PostgreSQL. The database remains the final authority for project membership and row access.

**Recommended initial multi-user database model:** preserve the existing database-derived actor model. Provision a distinct PostgreSQL LOGIN for each internal user and map that LOGIN to exactly one application user in pm.database_identities. Use separate runtime and verifier LOGIN capabilities for the same actor where delegated evidence verification is intended. Resolve the appropriate database identity for every authenticated request. Never use a shared database LOGIN to impersonate arbitrary users, and never accept actor IDs from MCP arguments or client-controlled headers.

This model is consistent with the current schema's session_user-based identity derivation and RLS policies. It requires a request-scoped identity-to-connection resolver before multi-user OAuth can be enabled. The current singleton ProjectManagerService with process-wide PM_RUNTIME_DSN / PM_VERIFIER_DSN is a single-actor adapter, not a multi-user implementation.

## 2. Identity vocabulary and trust boundaries

| Concept | Meaning | Authority |
|---|---|---|
| External identity | Pair of exact OIDC issuer and subject: (iss, sub) | IdP |
| Internal user | Stable application UUID | AI Project Manager database |
| Tenant | Organization/workspace security boundary | Application database |
| Project membership | User's role on one project | PostgreSQL project_members |
| Authentication | Proof that a request is associated with a valid external identity | OIDC / OAuth token validation |
| Authorization | Permission to perform an operation on a resource | Token scopes plus application policy |
| Project authorization | Membership and role check for a particular project | PostgreSQL RLS and write guards |
| MCP connection/session | Temporary protocol transport state | MCP server/client |
| Persistent project session | Durable work/recovery record | PostgreSQL pm.sessions and snapshots |

Authentication does not create project membership. A valid access token does not imply access to every project. ChatGPT workspace access is an outer platform gate; it does not replace application-level authorization.

### Identity mapping

The immutable lookup key is the exact pair (issuer, subject). Email is mutable, may be absent, may be reassigned, and is not an identity key. The current pm.app_users table already stores oidc_issuer and oidc_subject with a unique constraint; email is optional metadata.

Account linking must require proof of control of both identities or a controlled administrator-assisted recovery process. Never merge accounts solely because email addresses match. Preserve the internal user UUID when an identity provider changes by adding a verified identity link, not by rewriting project ownership history.

## 3. OAuth 2.1 and OIDC flow

Use Authorization Code with PKCE S256. Do not use implicit flow, resource-owner password credentials, or a client-credentials grant to impersonate a human. Treat ChatGPT as an OAuth client only to the extent its current custom MCP integration supports the required profile.

1. The MCP resource server exposes Protected Resource Metadata (RFC 9728) identifying its authorization server.
2. The client discovers authorization-server metadata (RFC 8414) or OpenID Provider discovery and verifies issuer and supported PKCE methods.
3. ChatGPT initiates browser authorization with the canonical MCP resource URI in the resource parameter, requested scopes, state, nonce where OIDC applies, and a PKCE S256 challenge.
4. The user authenticates at the IdP and grants the requested resource access.
5. The AS returns a single-use authorization code to the registered callback.
6. The client exchanges the code using the original PKCE verifier and the same resource indicator.
7. The AS issues a short-lived access token whose audience is the canonical MCP resource. An ID token, if issued, is used by the OIDC client to establish login and is not sent to MCP as a bearer token.
8. The client sends the access token in the Authorization header on every MCP HTTP request.

Redirect URIs must be exact registered HTTPS callbacks (or permitted local callbacks during development). Validate state, nonce, PKCE, issuer identification, code single-use, and redirect URI. Prefer pre-registered client metadata or a supported Client ID Metadata Document approach. Support Dynamic Client Registration only if required by the actual ChatGPT client profile and with registration abuse controls; do not assume DCR is mandatory or available.

### Access-token contract

The MCP resource server validates at minimum:

- Cryptographic signature using an allowlisted asymmetric algorithm and trusted issuer JWKS; reject alg=none, algorithm confusion, unknown keys, and invalid signatures.
- Exact issuer (iss), expected audience/resource (aud), expiry (exp), not-before (nbf), and sensible issued-at (iat).
- Authorized client identity (azp/client_id) where the provider and token format expose it.
- Required scopes for the requested operation.
- Token type and profile according to the selected provider's documented access-token format.
- A stable subject for application identity mapping. Prefer a signed access-token subject claim. If access tokens are opaque, use authenticated token introspection that returns the authoritative issuer and subject. If neither mechanism supplies a trustworthy subject, a broker must mint a resource-specific user-bound token; do not infer identity from email or from an ID token that ChatGPT does not send to the resource server.
- Tenant context only when signed by the trusted issuer; database membership must still confirm it.

Do not accept an ID token, a token for another API, a token from an untrusted issuer, or a token passed through from an unrelated upstream service. Never put bearer tokens in URLs.

### Scopes

Define a small stable vocabulary, for example:

- project:read
- project:write
- project:admin
- evidence:verify

Scopes are coarse API capabilities. They are not project grants. A token with project:read still cannot read a project unless the current database identity has OWNER, EDITOR, or VIEWER membership. A token without project:write cannot mutate even if the user is an EDITOR. The final permission is the intersection of valid token scope, tenant policy, project membership, and operation-specific database guards.

## 4. Internal user provisioning and database identity

### Provisioning sequence

1. Validate OIDC login and the access-token issuer/subject at the trusted authentication boundary.
2. Resolve or create pm.app_users by exact (oidc_issuer, oidc_subject). Email is profile metadata only.
3. Assign the internal user to a tenant through a separately authorized invitation, organization provisioning, or first-user bootstrap policy.
4. Create a per-user PostgreSQL runtime LOGIN, grant membership in exactly pm_runtime, and insert its pm.database_identities mapping as a trusted DBA/provisioning principal with identity_kind RUNTIME.
5. If the user is permitted to perform evidence verification, provision a separate verifier LOGIN mapped to the same internal user with identity_kind VERIFIER and membership in pm_verifier. Do not use one global verifier DSN to perform actions on behalf of arbitrary users.
6. Store database credentials in a secrets manager or an equivalent protected credential service. The MCP client and ChatGPT never receive database credentials.
7. Resolve the correct connection identity for each request. The connection's session_user must map to the authenticated internal user before any project data is read or written.

The current schema deliberately denies runtime access to pm.database_identities. Provisioning is an administrative function, not an MCP tool. Runtime and verifier logins are distinct capabilities and must not inherit one another.

### Connection routing and RLS

The current database derives actor identity from PostgreSQL session_user through pm.authenticated_actor(). RLS policies call that function and check pm.project_members. This is materially stronger than accepting a user_id argument or trusting a session variable supplied by the HTTP client.

The multi-user application must therefore select a database credential/connection bound to the verified internal user before invoking ProjectManagerService. It must not instantiate one global service with one shared runtime DSN for all incoming requests.

- Do not use a shared database connection pool across users unless every connection is cryptographically and transactionally bound to an identity by a separately reviewed database design.
- The safe initial option is per-user LOGIN identities and pools partitioned by database role/user, with bounded pool sizes and credential rotation.
- Never set a client-controlled PostgreSQL GUC such as app.user_id and assume RLS trusts it.
- Never grant application logins BYPASSRLS, superuser, CREATEROLE, or ownership of protected tables.
- Keep the privileged migration credential out of the application container.

A future identity-aware database proxy may reduce connection/role overhead, but it must preserve a database-verifiable, non-forgeable actor context. That is a separate architecture review; a plain shared LOGIN plus SET LOCAL user_id is not an acceptable shortcut.

## 5. Tenant and project authorization model

The current schema has project-level membership but no first-class tenant table. Multi-tenant production requires a new migration adding tenants, tenant_members, tenant_id on projects, and tenant-aware indexes and policies. A user's membership in a tenant must not automatically imply membership in every project unless an explicit tenant policy says so.

Recommended roles:

| Scope | Role | Authority |
|---|---|---|
| Tenant | TENANT_OWNER / TENANT_ADMIN / TENANT_MEMBER | Tenant membership, invitations, tenant configuration |
| Project | OWNER | Full project administration; only owner can approve decisions under current guards |
| Project | EDITOR | Read and mutate project work records, subject to operation guards |
| Project | VIEWER | Read-only project access |

Project authorization must verify both tenant membership and project membership. The active tenant is explicit in the request or selected by the user; the database verifies that the internal user belongs to it. Never infer tenant membership from email domain or a ChatGPT workspace name.

### Project ownership

Today project creation sets projects.owner_user_id from the database-derived actor and creates the OWNER membership atomically. The schema enforces exactly one owner and makes owner membership immutable. This is the correct ownership origin.

Owner transfer is not implemented. Future transfer must be a dedicated audited transaction with explicit acceptance by the new owner, a single-owner invariant, an immutable event, and rollback-safe authorization checks. Do not simulate transfer by direct membership edits.

### Collaboration

One user may own or participate in multiple projects. Multiple users may collaborate on one project by receiving explicit project_members entries. Membership invitations, acceptance, removal, role changes, tenant administration, and owner transfer require explicit service operations and audit events; they are not currently exposed as safe MCP operations. No collaborator gains access merely by knowing a project UUID.

## 6. Token lifecycle, expiry and revocation

- Access tokens should be short-lived (initial target 5–10 minutes, subject to provider constraints).
- Refresh tokens, if issued to ChatGPT, are held by the OAuth client/platform and must never be returned by MCP tools or written to application logs.
- Require refresh-token rotation and reuse detection for public clients where supported by the selected AS. Revoke the refresh-token family after detected reuse.
- Request offline_access only when advertised by authorization-server discovery and supported by the client. Never assume ChatGPT will receive or refresh a token.
- The MCP resource server validates every HTTP request; an established MCP protocol session does not exempt subsequent requests from token validation.
- On expired/invalid token, return 401 with the correct authorization challenge. The client must refresh or reauthorize. Do not silently downgrade to the deployment-scoped static bearer token.
- On insufficient scope or project membership, return 403 (or a non-enumerating not-found response where revealing resource existence would leak information).
- Project membership is checked in PostgreSQL for every operation. A membership revocation therefore blocks the next database transaction even if an access token remains unexpired.
- User disablement or account compromise requires application-side account disablement and IdP grant/refresh-token revocation. JWT revocation latency is bounded by token TTL unless online introspection or a revocation/version check is used.
- In-flight transactions may complete if revocation races with them. Keep tool transactions short; high-risk operations may require a fresh authorization check immediately before commit.

## 7. Critical design answers

| Question | Decision |
|---|---|
| One user, multiple ChatGPT conversations, same project? | Yes. Each conversation independently authenticates as the same internal user and resolves the same project membership. |
| One user, multiple projects? | Yes. Project selection and membership are independent per project. |
| Multiple authorized users, one project? | Yes. Explicit OWNER/EDITOR/VIEWER memberships; tenant membership is an additional boundary. |
| How is ownership established? | Database-derived actor at project creation; atomic owner membership. Transfer is not yet implemented. |
| Identity across MCP reconnects? | Revalidate bearer token on every request and remap iss/sub to the same internal user. Never depend on an MCP session ID. |
| Access token expires during workflow? | 401; client refreshes/reauthorizes and retries only with idempotency protection for writes. |
| How are permissions revoked on a live MCP session? | PostgreSQL membership is rechecked for each operation; the next operation is denied. |
| Original IdP account lost? | Use IdP recovery or a separately verified account-linking/recovery procedure. Never reassign by matching email. Preserve internal user ID and audit the identity-link change. |
| How prevent wrong-project recovery? | Resolve by explicit project ID or exact search result, display canonical name/tenant, require disambiguation when ambiguous, and rely on RLS. Never auto-select a fuzzy or merely recent project. |

## 8. Required implementation dependencies

1. Select the IdP/AS and document issuer, discovery endpoints, supported signing algorithms, key rotation, client-registration model, token format, revocation/introspection, refresh-token behavior, and tenant claims.
2. Decide whether one provider is both IdP and AS or whether a dedicated OAuth broker is needed to mint an MCP-resource audience token.
3. Add tenant schema and membership policies through a new migration; never rewrite applied migration 0001.
4. Build trusted user provisioning, per-user runtime/verifier database identities, credential rotation, and a request-scoped identity/connection resolver.
5. Refactor the singleton service boundary so every MCP request carries a validated principal and uses the matching database identity without allowing tool arguments to select it.
6. Implement OAuth protected-resource metadata, authorization-server discovery compatibility, token validation, challenge responses, scopes, revocation, and audit events.
7. Add project invitation/member lifecycle and audited ownership transfer only after product rules are approved.
8. Test RLS with at least two tenants, two users in one tenant, users in separate tenants, all project roles, revoked memberships, and concurrent requests.

## 9. Explicit current limitations

The current branch has no OAuth/OIDC endpoints, no JWKS validation, no per-user token routing, no tenant tables, no membership invitation APIs, no owner transfer, and no actual multi-user MCP deployment. Its static bearer middleware is deployment-scoped and bound to one configured database LOGIN. These design documents do not change that implementation or claim that ChatGPT connectivity exists.

## References

- [MCP Authorization specification](https://modelcontextprotocol.io/specification/2025-11-25/basic/authorization)
- [OAuth 2.0 Protected Resource Metadata, RFC 9728](https://www.rfc-editor.org/rfc/rfc9728)
- [OAuth 2.0 Authorization Server Metadata, RFC 8414](https://www.rfc-editor.org/rfc/rfc8414)
- [Resource Indicators for OAuth 2.0, RFC 8707](https://www.rfc-editor.org/rfc/rfc8707)
- [OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html)
- [Connecting custom MCP servers in ChatGPT](https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt)
