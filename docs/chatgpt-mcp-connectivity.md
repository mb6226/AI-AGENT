# ChatGPT-to-MCP Connectivity Architecture

**Status:** DESIGN PROPOSAL — no ChatGPT connection or OAuth flow is implemented  
**Baseline:** `3e99da59b0a0e2854e677774818ca7e55f4960af`  
**Transport already present:** MCP Streamable HTTP at `/mcp/`  
**Target:** Per-user, OAuth-authorized access to PostgreSQL-backed project tools.

## 1. Product and platform boundary

The current server has a working Streamable HTTP MCP endpoint, a static bearer-token middleware, and a single configured PostgreSQL runtime identity. Those facts prove protocol/runtime behavior in CI; they do not prove OAuth interoperability with ChatGPT or multi-user authorization.

A real integration has three independently controlled systems:

| System | Controlled by | Responsibilities |
|---|---|---|
| ChatGPT custom app/MCP client | OpenAI and the user's workspace/account | Connector creation, MCP client behavior, browser authorization UX, token storage/use/refresh behavior, tool discovery, user confirmation UX, app availability and workspace access |
| Authorization server / OIDC provider | AI Project Manager operator and selected identity provider | Human login, consent, client registration, code/token issuance, refresh and revocation, stable issuer/subject, scopes and resource audience |
| AI Project Manager MCP resource server | This repository/operator | HTTPS MCP endpoint, OAuth resource metadata, token validation, principal mapping, project selection, authorization, RLS-bound database operations, durable project memory and audit logs |

The identity provider does not decide which project a user may read unless it is explicitly integrated with application policy. ChatGPT's workspace RBAC does not replace project_members or PostgreSQL RLS. The MCP server must treat every request as untrusted until its token and project permissions are validated.

## 2. ChatGPT compatibility assumptions

OpenAI's current Help Center describes custom remote MCP server connections, HTTPS endpoints, configurable authentication, OAuth authorization during tool scanning, and custom app testing. It documents plan/workspace constraints: full custom MCP support is available for Business and Enterprise/Edu workspaces on ChatGPT web; Pro has limited read/fetch support. Business workspace creation/publication is admin/owner controlled; Enterprise/Edu supports additional RBAC controls. Availability and controls may change, so the actual target account and workspace must be tested at implementation time.

The same documentation warns that OAuth providers must issue refresh tokens when persistent connectivity requires them. It describes offline_access and discovery metadata as the conventional configuration, and notes that without refresh capability users may need to reauthorize after access expires. The MCP authorization specification permits clients to request offline_access when advertised; it does not guarantee that a provider or ChatGPT client will issue or retain refresh tokens.

Therefore:

- **ASSUMED until tested:** ChatGPT can complete the exact OAuth discovery, PKCE, resource-indicator, callback, token and refresh profile implemented by the chosen provider.
- **NOT ASSUMED:** a generic MCP SDK client behaving correctly means ChatGPT will behave identically.
- **NOT ASSUMED:** the ChatGPT conversation ID or workspace member ID is passed to the MCP server as a stable, trusted identity claim.
- **NOT ASSUMED:** a workspace-level shared credential provides per-user identity.
- **NOT ASSUMED:** the current static bearer token is a supported substitute for OAuth user authorization.
- **REQUIRED:** test on the actual ChatGPT plan, web surface, workspace policies and connector configuration intended for users.

If the actual ChatGPT MCP client cannot interoperate with a selected provider's required OAuth profile, stop and resolve the compatibility gap. Do not weaken token validation or introduce a shared credential to make the connector appear to work.

## 3. Target connection and authorization sequence

The target authorization server is either the selected OIDC provider itself or a dedicated OAuth broker that federates to it and issues access tokens for the AI Project Manager resource. The MCP resource URI is a canonical, stable HTTPS URI, for example `https://mcp.example.invalid/mcp`; the final production URI must be chosen and registered before token issuance.

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant C as ChatGPT MCP client
    participant M as AI Project Manager MCP resource
    participant A as OAuth/OIDC authorization server
    participant D as PostgreSQL

    U->>C: Add/connect custom MCP app
    C->>M: MCP request without access token
    M-->>C: 401 + Protected Resource Metadata location
    C->>M: Fetch RFC 9728 resource metadata
    M-->>C: Authorization server and resource metadata
    C->>A: Discover authorization endpoints and capabilities
    A-->>C: Issuer, endpoints, JWKS, PKCE and scopes metadata
    C->>U: Open authorization/consent page
    U->>A: Authenticate and approve requested scopes
    A-->>C: Authorization code to registered callback
    C->>A: Exchange code + PKCE verifier + resource
    A-->>C: Resource-audience access token (+ refresh token if supported)
    C->>M: MCP initialize/tools/list with bearer token
    M->>M: Validate token and map (iss, sub) to internal user
    M->>D: Resolve user-specific DB identity and project membership
    D-->>M: RLS-authorized project context
    M-->>C: MCP capabilities and tool descriptions
    C->>M: Tool call with bearer token
    M->>M: Revalidate token and required scope
    M->>D: Execute under user-bound PostgreSQL LOGIN
    D-->>M: Project-scoped result under RLS
    M-->>C: Structured tool result
    C-->>U: Present result / request confirmation where applicable
```

### Responsibility by step

1. **Connection creation:** ChatGPT user/admin creates a custom app and supplies the public HTTPS MCP endpoint and authentication mode. This is a platform action, not an API the repository can perform.
2. **Resource discovery:** MCP server serves RFC 9728 Protected Resource Metadata and advertises the AS. The exact metadata URL and challenge format must match the MCP authorization specification and ChatGPT client.
3. **Authorization-server discovery:** ChatGPT obtains OIDC or OAuth AS metadata. The provider owns its issuer, endpoints, JWKS and supported grant capabilities.
4. **Human authentication and consent:** The provider authenticates the user. ChatGPT opens and handles the authorization callback as the OAuth client.
5. **Code exchange:** ChatGPT exchanges the single-use code using PKCE S256 and the same resource indicator. ChatGPT's precise client registration method (pre-registered, Client ID Metadata Document, or DCR) must be established through compatibility testing.
6. **Resource authentication:** The MCP server validates the access token on every HTTP request. The server does not trust a browser callback or client-supplied identity header.
7. **Internal identity mapping:** The server resolves exact (iss, sub) to pm.app_users.id and a trusted database identity.
8. **Project authorization:** PostgreSQL RLS and write guards verify tenant and project membership for each database operation.
9. **Tool execution:** ChatGPT chooses and invokes tools; the server decides whether the authenticated user may perform the requested operation.
10. **User confirmation:** ChatGPT may show confirmation for consequential writes depending on platform/app permissions and action context. This is an additional UX safety layer, not a replacement for server-side authorization or business rules.

## 4. MCP HTTP authorization contract

The target resource server must:

- Serve Protected Resource Metadata per RFC 9728 and include the configured authorization server(s).
- Advertise a canonical resource identifier and supported scopes accurately.
- Return a standards-compliant 401 challenge with a resource-metadata reference for an unauthenticated/invalid request.
- Validate the access token before accepting MCP initialize, tools/list, tool invocation, notifications or other protected HTTP operations.
- Require the Authorization header on every HTTP request, including requests belonging to an established MCP protocol session.
- Reject access tokens with the wrong issuer, audience, signature, time window, token type or scope.
- Never accept tokens in query strings and never forward the incoming token to unrelated upstream services.
- Return 401 for missing/invalid/expired credentials and 403 for insufficient scope or authorization, while using non-enumerating resource responses where appropriate.
- Advertise tool security requirements using MCP/tool metadata supported by the selected MCP SDK and ChatGPT client. Verify the SDK's generated metadata; do not assume decorator syntax creates the required OAuth contract.
- Keep health endpoints unauthenticated only if they reveal no project or identity information. The current liveness/readiness endpoints follow that intended boundary.

The current BearerTokenMiddleware performs constant-time comparison against one static process token. It does not parse JWTs, discover issuers, validate audiences/scopes, refresh tokens, revoke grants, or map per-request users. It must be replaced or placed behind a rigorously designed OAuth resource-server boundary before public multi-user use.

## 5. Token expiry, refresh and reconnect behavior

An MCP transport session is not an authorization lease. Every HTTP request must carry a valid resource access token.

- When the access token expires, the MCP resource server returns 401 with an authorization challenge.
- ChatGPT may refresh the token if its OAuth client implementation has a valid refresh token and the provider supports the configured refresh flow. This behavior must be observed in the actual ChatGPT connection test.
- If refresh is unavailable, revoked, expired, or rejected, the user must complete authorization again.
- The server never accepts an expired token merely because an MCP session was initialized earlier.
- After reauthorization, a new MCP protocol session may be created. The authenticated user is resolved from the new access token; the project is resolved separately from explicit project selection.
- A write whose response was lost must be retried only with its original idempotency key and request body. The database idempotency record and expected project sequence protect against duplicate writes and stale state.
- Never retry a non-idempotent write with a newly generated idempotency key after an ambiguous network failure.

Refresh tokens are credentials for the OAuth client, not MCP tool data. The server should not store ChatGPT's refresh token. If the selected AS is a federation broker and stores upstream provider refresh tokens, those are separate encrypted server-side credentials with independent rotation and revocation.

## 6. Per-user versus shared ChatGPT connections

A custom app may be created or published at workspace level, but authorization must still be user-bound for a collaborative multi-user product.

**Required behavior:** every end user obtains their own OAuth grant, and every access token resolves to that user's internal application identity. Workspace publication controls whether the app can be discovered/used; project membership controls what data the user can access.

A single admin-managed shared token or shared database LOGIN would make all calls appear to originate from one application actor. That design destroys user attribution and makes project RLS unable to distinguish members. It is prohibited for multi-user access.

If the ChatGPT platform mode being tested supports only a shared connection for the intended deployment, it cannot satisfy this architecture's multi-user isolation requirement. Limit it to a clearly designated single-user/service integration or choose a supported per-user authorization mode; do not infer user identity from conversation text.

## 7. Project context and tool API contract

After authentication, ChatGPT should discover and invoke project tools in this order:

1. `list_accessible_projects` — list only projects the current user can access, scoped to an explicitly selected tenant; return stable project ID, name, slug, role, and minimal disambiguating metadata.
2. User selects a project by explicit ID or an unambiguous exact result. If the name is ambiguous, ask the user to choose. Never silently choose the most recent project.
3. `get_project_recovery` — retrieve canonical project identity, current projections, authoritative event history, integrity status and latest snapshot checkpoint.
4. `get_project_history_page` (or equivalent) — retrieve remaining event pages when history is larger than one response. Every page is bound to the same project, user, tenant and recovery watermark.
5. Invoke work tools with explicit project ID, expected project sequence/version and idempotency key.

The current server exposes get_project_recovery(project_id) but not a dedicated accessible-project listing tool or paginated event-history API. These are required API additions, not capabilities to assume today. Until added, project selection must use an existing authorized project ID supplied by the user; a tool must not enumerate or guess projects.

Tool outputs should be structured, bounded, and explicit about unsupported fields. ChatGPT conversation memory is not the authoritative store. The database is the source of truth.

## 8. Compatibility test plan before any launch

A real ChatGPT connection is a separate acceptance milestone. Use a disposable tenant and test accounts only.

| Test | Required observable result |
|---|---|
| Connector creation | Target ChatGPT plan/workspace permits custom MCP app creation and the endpoint is accepted |
| OAuth discovery | ChatGPT successfully reads resource and AS metadata |
| PKCE | Authorization code exchange succeeds with S256 |
| Resource binding | MCP rejects token with wrong audience |
| Issuer/key validation | MCP rejects wrong issuer, invalid signature and unknown signing key |
| User binding | Two distinct ChatGPT users map to two distinct internal user IDs |
| Project authorization | User A cannot read or mutate User B's private project |
| Collaboration | Explicitly added viewer/editor can access only the shared project at their role |
| Reconnect | Reconnect/new protocol session retains user identity but not implicit project selection |
| Expiry | Expired token gets 401; refresh or reauthorization succeeds without relaxing validation |
| Revocation | Revoked refresh grant cannot obtain new access; revoked project membership blocks the next operation |
| Tool scan | ChatGPT discovers the expected tool names, descriptions, schemas and security metadata |
| Write confirmation | Consequential actions behave as configured in the actual platform UX |
| New conversation | User selects the same project and database recovery returns the authoritative history |

A successful generic MCP SDK test is necessary but insufficient. Record ChatGPT product surface, plan, workspace policy, date, connector configuration, OAuth provider metadata, and the results of every row above.

## 9. External references

- [OpenAI: Connecting custom MCP servers in ChatGPT](https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt)
- [OpenAI: Building with the Apps SDK](https://help.openai.com/en/articles/12515353-building-with-the-apps-sdk)
- [MCP Authorization specification (2025-11-25)](https://modelcontextprotocol.io/specification/2025-11-25/basic/authorization)
- [MCP Authorization security considerations](https://modelcontextprotocol.io/specification/2025-11-25/basic/authorization#security-considerations)
- [OAuth 2.0 Protected Resource Metadata, RFC 9728](https://www.rfc-editor.org/rfc/rfc9728)
- [OAuth 2.0 Resource Indicators, RFC 8707](https://www.rfc-editor.org/rfc/rfc8707)

## 10. Status statement

**VERIFIED:** The repository's Streamable HTTP MCP transport and static bearer authentication have passed the existing PostgreSQL/Compose CI integration tests.

**DESIGNED:** The OAuth/OIDC resource-server flow, per-user identity mapping, RLS routing, project recovery sequence, and ChatGPT compatibility test plan in this document.

**NOT TESTED:** ChatGPT connector creation, OAuth authorization against a real provider, refresh-token behavior in ChatGPT, per-user ChatGPT identity propagation, and real ChatGPT conversation continuity.

No OAuth code, cloud resource, public endpoint, or hosting cost is introduced by this design.
