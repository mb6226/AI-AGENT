# M0 — PostgreSQL Multi-user Identity-Routing Decision

**Status:** RECOMMENDED DESIGN — not implemented or approved  
**Baseline:** `b315b4c8e5df96c9772d826e5f0008851996bea9`  
**Importance:** Critical security boundary. Do not enable multi-user OAuth until M1/M2 prove end-to-end actor binding.

## 1. Verified current implementation

Repository inspection at the baseline confirmed:

1. `pm.app_users` stores internal UUID, `oidc_issuer`, `oidc_subject`, optional email and a unique constraint on exact `(oidc_issuer, oidc_subject)`.
2. `pm.database_identities` maps a PostgreSQL role name to one internal `user_id`, an `identity_kind` (`RUNTIME` or `VERIFIER`) and an enabled flag.
3. `pm.authenticated_actor()` reads `session_user`, checks membership in `pm_runtime` or `pm_verifier`, looks up exactly that login in `pm.database_identities`, checks enabled and capability-kind consistency, then returns the internal user UUID.
4. Runtime and verifier capability roles are NOLOGIN, NOINHERIT, NOSUPERUSER, NOBYPASSRLS, and application logins are expected to inherit only the appropriate capability role.
5. Project RLS policies and service guards use database-derived actor identity and project membership. The schema denies application roles direct access to identity mapping and uses SECURITY DEFINER identity functions with fixed search paths.
6. `ProjectManagerService` is constructed as a module-level singleton in `mcp_server.py`. Its constructor reads process-wide `PM_RUNTIME_DSN` and `PM_VERIFIER_DSN` (verifier defaults to runtime DSN). Each operation opens a psycopg connection using one of these global DSNs.
7. Current HTTP authentication is a static deployment-scoped bearer token compared in constant time by ASGI middleware. It does not validate OAuth issuer, audience, signature, subject, scope or user.
8. There is no tenant table or tenant-aware RLS. Project membership supports OWNER/EDITOR/VIEWER, but membership lifecycle/invitation APIs and owner transfer are absent.

This confirms that current code is a single configured database actor per process. It is not a multi-user OAuth service.

## 2. Alternatives

| Criterion | A. Per-user PostgreSQL LOGIN | B. Shared LOGIN + trusted identity-aware DB proxy | C. Shared LOGIN + client identity/GUC/header | D. One DB login per tenant/service |
|---|---|---|---|---|
| `session_user` maps directly to user | Yes | Only if proxy establishes a database-verifiable identity that cannot be changed by client | No | Maps to tenant/service, not individual user |
| RLS user identity | Existing function works with one role mapping per user | Requires new trusted DB-side identity mechanism or proxy-created role/session identity | Unsafe; client can spoof | Cannot distinguish users in tenant |
| Security model | Native PostgreSQL LOGIN is authenticated identity | Potentially strong but proxy becomes trusted identity authority | Prohibited | Inadequate for project-level user membership |
| Connection pooling | Pool partitioned per user/capability | Potentially efficient shared backend pool | Efficient but insecure | Moderate |
| Credential lifecycle | Many credentials/roles; automate and vault | Proxy certificates/credentials and secure principal channel | One credential | Fewer credentials but wrong security granularity |
| Concurrent cross-user requests | Safe if pools are strictly partitioned | Safe only if proxy binds each transaction and prevents identity bleed | Unsafe | Cross-user authorization risk |
| Auditability | `session_user` directly records DB principal | Requires trustworthy proxy audit and transaction binding | User assertion is forgeable | Only tenant/service audit |
| Operational complexity | Moderate-to-high at large user count | High design and assurance burden | Low but unacceptable | Medium |
| RLS preservation | Strong; current policy unchanged initially | Possible, but may require policy/function change | Breaks security assumptions | Does not preserve per-user semantics |
| Recommendation | **Preferred initial architecture** | Future alternative after independent security review | **REJECTED** | **REJECTED for end-user identity** |

## 3. Decision

**RECOMMENDED: Alternative A — dedicated PostgreSQL LOGIN per internal application user, with distinct runtime and verifier LOGINs when verifier capability is granted.**

This is the only evaluated option that directly preserves the current `session_user`-derived actor model without introducing a new trusted identity translation component.

Status is RECOMMENDED, not APPROVED. Product-owner approval and M1/M2 design review are still required.

### Why A wins

- PostgreSQL itself authenticates the database session principal.
- Existing `pm.authenticated_actor()` already maps `session_user` to exactly one internal user.
- Existing RLS predicates need not trust a client-supplied actor variable.
- A connection can be pooled only inside a single database principal/capability boundary.
- Database audit records the role actually used, rather than a user claim asserted by application code.
- A compromised HTTP request cannot choose a different database role if the credential resolver is server-side and not exposed to tool arguments.

### Cost and scalability

The trade-off is role/credential and pool cardinality. A naïve pool per user can consume too many PostgreSQL connections. Therefore:
- Use bounded per-principal pools with a global connection budget and idle eviction.
- Set hard per-user and per-capability pool caps.
- Prefer short-lived direct connections or a PostgreSQL-aware pooler configured so the authenticated backend identity is preserved.
- Never use transaction pooling in a way that changes the database identity observed by `session_user`.
- Benchmark realistic concurrent-user counts and pool churn before production.
- If per-user login cardinality becomes a bottleneck, revisit Alternative B; do not silently switch to a shared login.

## 4. Why B is not the initial choice

A trusted identity-aware proxy could be viable if it authenticates the application to PostgreSQL using a controlled privileged mechanism and independently binds every database transaction to a validated user identity that the client cannot alter. However, the current schema's `session_user` identity function will see the proxy's shared login unless the proxy uses distinct backend identities or a new database-verifiable context design.

Any future B proposal must define:
- Cryptographic authentication between app and proxy, including replay protection.
- A trusted mapping from validated `(iss, sub)` to internal user ID performed inside the trusted boundary.
- How PostgreSQL receives and verifies that identity without a client-settable GUC, HTTP header, arbitrary `SET ROLE`, or untrusted session variable.
- Transaction-level binding, reset-on-return, rollback and cancellation behavior.
- Pooling rules that prevent identity state from leaking across concurrent requests.
- A database-side enforcement mechanism that fails closed when the proxy is unavailable or context is invalid.
- Independent security review and adversarial concurrency tests.

A proxy that merely accepts `X-User-ID`, `user_id` in JSON, or `SET LOCAL app.user_id` is not Alternative B; it is prohibited Alternative C.

## 5. Prohibited design

**REJECTED:** One shared PostgreSQL LOGIN plus any client-controlled `user_id`, HTTP header, MCP argument, JWT claim copied without server-side verification, or PostgreSQL GUC as the database actor.

Even if the API validates a JWT, a shared DB login plus freely settable GUC means the database does not independently authenticate the actor. A bug, injection or compromised application path could set another user's identity. This would weaken the existing trust boundary and invalidate the reason for using `session_user`.

Also prohibited:
- Application roles with SUPERUSER, BYPASSRLS, CREATEROLE, table ownership or membership in migration role.
- Runtime access to `pm.database_identities`.
- Shared verifier LOGIN used to approve evidence for arbitrary users without an explicitly approved independent verifier identity model.
- Fallback to a privileged/shared database credential when user mapping fails.

## 6. Concrete future request lifecycle

```mermaid
sequenceDiagram
    participant C as ChatGPT client
    participant AS as OAuth Authorization Server
    participant API as MCP resource server
    participant ID as Identity resolver / credential vault
    participant PG as PostgreSQL
    C->>API: MCP request + Bearer access token
    API->>AS: JWKS/discovery cache (refresh on safe key miss)
    API->>API: Verify signature, iss, aud, exp, nbf, iat, typ, client, scope
    API->>ID: Resolve exact (iss, sub)
    ID->>ID: Confirm enabled internal user + tenant context
    ID->>ID: Select per-user runtime/verifier credential
    ID-->>API: Internal UUID + capability-specific DSN/credential handle
    API->>PG: Connect using dedicated per-user LOGIN
    PG->>PG: session_user -> pm.database_identities -> actor UUID
    PG->>PG: RLS + tenant membership + project_members + operation guards
    PG-->>API: Authorized result or deny
    API-->>C: MCP result / 401 / 403 / non-enumerating 404
    API->>API: Audit correlation, actor, resource and outcome (no secrets)
```

Detailed requirements:
1. Validate OAuth access token before opening a project-data connection.
2. Resolve `(iss, sub)` to one enabled internal user UUID in trusted application identity storage.
3. Resolve the database identity from internal UUID and required capability, never from client input.
4. Select runtime LOGIN for ordinary operations. Select verifier LOGIN only for explicitly authorized verification operations.
5. Obtain the credential from a secrets manager or equivalent protected credential service; do not return DSN or credential to ChatGPT.
6. Connect using that user's dedicated LOGIN. Verify `SELECT pm.require_runtime_identity()` (or verifier identity) returns the same internal UUID resolved from token before executing the business operation. A mismatch is a security incident and must abort.
7. Execute transaction. PostgreSQL RLS derives actor from `session_user`; tenant and project checks are enforced by DB policy.
8. Return connection to a pool keyed by exact database role and capability only after rollback/reset/health checks. No cross-user pool sharing.
9. Emit audit event with internal user ID, database role identifier, tenant/project IDs, operation, correlation ID and result. Do not log DSN, password, bearer token or refresh token.

## 7. Connection pooling and concurrency rules

- Pool key MUST include immutable database role identity and capability kind, not just host/database.
- A connection authenticated as User A must never be checked out for User B.
- Runtime and verifier pools are distinct.
- Pool objects are created/retired only by trusted server-side identity lifecycle code.
- Credential rotation must drain old pools and close connections authenticated with the old secret; changing a role password does not magically reauthenticate existing sessions.
- Deprovisioning disables the mapping and revokes/rotates LOGIN credentials; terminate active sessions where incident policy requires. Mapping disabled state is checked by `pm.authenticated_actor()` on each new transaction/function call.
- Limit total concurrent connections and use backpressure rather than falling back to a shared actor.
- Test simultaneous User A/User B operations, pool reuse, cancellation, exceptions, transaction rollback, credential rotation and disabled identities.

## 8. Runtime and verifier identity policy

The current `PM_VERIFIER_DSN` defaults to `PM_RUNTIME_DSN` if not configured. This is acceptable only in the current single-actor/test setup where the mapping and capability policy make the intended role explicit. It is not a safe multi-user routing strategy.

Future resolver requirements:
- Per-user runtime LOGIN always maps to `identity_kind='RUNTIME'`.
- Per-user verifier LOGIN exists only when a policy grants that user verifier capability, maps to `identity_kind='VERIFIER'`, and is used only for evidence-verification code paths.
- Do not let an ordinary runtime identity invoke privileged verifier functions by choosing a tool parameter.
- Decide whether evidence verification is an action by the same human user or an independent reviewer. If independent review is required, the verifier principal must be a separately authorized reviewer, not an automatic duplicate of every end-user.

## 9. Operational failure modes

| Failure | Required behavior |
|---|---|
| Token valid, no internal user mapping | Deny; no shared DB fallback |
| User disabled | Deny; terminate or drain active sessions under incident policy |
| Missing/disabled DB identity mapping | PostgreSQL identity function denies |
| Runtime token routed to verifier LOGIN | Deny capability mismatch |
| Credential vault unavailable | Fail closed; do not use cached cross-user credential |
| Pool exhausted | Backpressure/503; never borrow another user's connection |
| Role password rotated | Drain/recreate only that role's pools; alert on stale sessions |
| Wrong actor returned by PostgreSQL | Abort before operation; high-severity security alert |
| Proxy (future B) cannot prove context | Deny transaction |
| Tenant membership revoked | Next DB authorization check denies |

## 10. Implementation prerequisites and acceptance tests

M1 must add tenant schema and tenant-aware RLS before multi-tenant onboarding. M2 must refactor the singleton service into a request-scoped principal/connection boundary and automate credential lifecycle.

Required tests:
- Two users, two internal UUIDs, two database LOGINs; no role maps to multiple users.
- Same user runtime/verifier identities map to the same internal user but different capability kinds.
- Client cannot select actor, tenant, role or DSN.
- RLS denies cross-user and cross-tenant access even with known project UUID.
- Concurrent requests across users never share backend identity.
- Pool exception/rollback/cancellation cannot leak actor context.
- Disabled mapping and rotated credentials fail closed.
- Existing single-user Compose acceptance remains unchanged.

## 11. Unresolved questions

- What active-user and concurrency scale should the initial deployment support?
- What PostgreSQL connection budget and pooler deployment are acceptable?
- Is a separate verifier actor needed, and who can verify evidence?
- Is per-user credential storage/rotation acceptable operationally?
- What is the maximum acceptable account-deprovisioning/revocation latency?
- Is a trusted DB proxy worth a future separate architecture review?
