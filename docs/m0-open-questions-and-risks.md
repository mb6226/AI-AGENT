# M0 — Open Questions, Risks and Acceptance Evidence

**Status:** OPEN REGISTER — no product-owner approvals recorded  
**Baseline:** `b315b4c8e5df96c9772d826e5f0008851996bea9`  
**Milestone:** M0 architecture and provider decisions only.

## 1. Open product-owner decisions

| ID | Question / decision | Why it blocks | Proposed default | Status |
|---|---|---|---|---|
| Q-01 | Is the product consumer CIAM, B2B SaaS, or internal workforce? | Selects correct identity product and tenant model | B2B SaaS with internal application tenants, subject to confirmation | UNRESOLVED |
| Q-02 | Approve Auth0 as first provider candidate? | Enables a real metadata/ChatGPT compatibility spike | Auth0 conditional recommendation | UNRESOLVED |
| Q-03 | Is managed SaaS identity acceptable? | Auth0/ZITADEL/Entra are managed options; Keycloak self-hosting adds operations | Managed SaaS acceptable only after region/DPA/cost approval | UNRESOLVED |
| Q-04 | What is the monthly identity-provider budget ceiling and expected MAU? | Cannot compare commercial cost or choose plan without usage assumptions | No spend until approved | UNRESOLVED |
| Q-05 | Which region/data residency and privacy obligations apply? | Provider region and data processing terms affect architecture | No region selected | UNRESOLVED |
| Q-06 | Must each ChatGPT user authorize individually, or is workspace-level shared access intended? | Shared app identity can collapse users and violate per-user data isolation | Require distinct user identity; shared credential is prohibited | UNRESOLVED |
| Q-07 | Which ChatGPT plan/workspace and who has custom MCP admin permission? | Availability, callback, registration and user permissions are plan/workspace controlled | Business or Enterprise/Edu web only, subject to account confirmation | UNRESOLVED |
| Q-08 | Should Auth0 issue tokens directly, or federate to another corporate IdP? | Defines stable issuer, account recovery and identity ownership | Auth0 as AS/broker with optional upstream IdP; confirm issuer stability | UNRESOLVED |
| Q-09 | Who may verify evidence: same user or independent reviewer? | Determines verifier database identity provisioning and authorization | Separate explicit verifier entitlement; do not assume every user is a verifier | UNRESOLVED |
| Q-10 | What is the initial user/concurrency/connection target? | Per-user LOGIN pool sizing and DB capacity | Unknown; benchmark before production | UNRESOLVED |
| Q-11 | What recovery assurance is required for lost/compromised IdP accounts? | Account takeover could transfer project access | Proof of control of both identities or dual-control recovery | UNRESOLVED |
| Q-12 | What is the required access-token lifetime and revocation SLA? | JWT revocation and disabled-user behavior | 5–10 minute access token target; immediate local disable check | UNRESOLVED |
| Q-13 | Should tenant members automatically see all tenant projects? | Defines tenant/project authorization semantics | No; require explicit project membership | UNRESOLVED |
| Q-14 | How are initial projects grouped into tenants? | Required for M1 migration | One initial tenant for existing projects, preserving project IDs/history | UNRESOLVED |
| Q-15 | Is a future identity-aware DB proxy acceptable if per-user logins become operationally expensive? | Determines scaling fallback | Not in M0; separate security review only | UNRESOLVED |

## 2. Risk register

| ID | Risk | Probability / impact | Trigger | Mitigation | Status |
|---|---|---|---|---|---|
| R-01 | Generic OIDC is mistaken for ChatGPT MCP compatibility | Medium / Critical | Discovery succeeds but client registration/resource binding fails | Test OpenAI's exact metadata, callback, PKCE and registration profile; no compatibility claim before test | OPEN |
| R-02 | Access token audience is not bound to MCP resource | Medium / Critical | `resource` is ignored or maps to generic provider audience | Exact RFC 8707 test; reject wrong audience; Auth0 compatibility profile required for recommendation | OPEN |
| R-03 | Authorization-server mix-up | Low-Medium / High | Multiple AS or callback mismatch | RFC 9207 issuer identification, exact issuer comparison, state/PKCE; test error responses too | OPEN |
| R-04 | Refresh tokens are not issued/rotated by client/provider | Medium / High | ChatGPT connection stops after access-token expiry | Verify offline_access discovery and real ChatGPT renewal; reauth fallback; never accept expired token | OPEN |
| R-05 | JWT remains usable after grant revocation | Medium / High | Compromised JWT used before expiry | Short TTL, internal user disable/version check each request, revoke refresh grant; define latency SLA | OPEN |
| R-06 | Shared global DSN used after OAuth is introduced | High / Critical | Two users reach same singleton service | M2 request-scoped resolver is hard prerequisite; per-user LOGIN and concurrent isolation tests | OPEN |
| R-07 | Pool connection crosses user boundary | Medium / Critical | Connection reused across principals | Pool partition by role+capability, bounded pools, adversarial concurrency tests | OPEN |
| R-08 | Tenant boundary omitted | High / Critical | Different organizations use same project DB | M1 tenant schema and tenant-aware RLS before multi-user onboarding | OPEN |
| R-09 | Email-based account linking takeover | Medium / Critical | Same email claimed by different issuer/account | Exact (iss,sub); proof of both identities; no automatic email merge | OPEN |
| R-10 | Shared verifier identity authorizes arbitrary users | Medium / High | Global PM_VERIFIER_DSN used in multi-user context | Per-user verifier LOGIN or independently authorized reviewer; product decision | OPEN |
| R-11 | DCR endpoint abuse | Medium / High | Unauthenticated clients register arbitrary redirect URIs | Prefer CIMD or pre-registration; if DCR, restrict schemes/redirects, rate-limit and monitor | OPEN |
| R-12 | Provider pricing or region unsuitable | Medium / Medium-High | MAU/add-on costs or data residency constraints emerge | Obtain current quote and DPA/region review before creating tenant or spend | OPEN |
| R-13 | Per-user database roles/pools do not scale | Medium / High | Role count, connection pressure, secret rotation overhead | Capacity benchmark, pool limits/eviction; consider proxy only with non-forgeable DB identity proof | OPEN |
| R-14 | Existing project migration alters history | Low / Critical | Backfill rewrites project/event identifiers or hashes | New migration only; preserve IDs and event bytes; before/after integrity checks | OPEN |
| R-15 | Existing Compose/integration behavior regresses | Low / High | Architecture docs/workflow changes alter runtime | Documentation-only deliverables; run full existing CI and Compose acceptance | OPEN |

## 3. ChatGPT-specific verified facts and limits

**VERIFIED from current OpenAI documentation**
- Custom MCP server connections and full MCP support are available on ChatGPT Business and Enterprise/Edu on web. Workspace policies and permissions apply.
- Business: admins and owners create and publish custom MCP apps.
- Enterprise/Edu: admins/owners create and test; RBAC can grant selected members developer permission; only admins/owners publish.
- Server connection uses a public HTTPS MCP endpoint or supported secure MCP tunnel.
- OpenAI documents OAuth 2.1 Authorization Code + PKCE S256.
- Resource Protected Metadata (RFC 9728) must identify the authorization server.
- AS metadata must advertise PKCE S256.
- ChatGPT sends the `resource` parameter to authorization and token endpoints; AS should bind it into access-token audience.
- OpenAI supports CIMD, DCR and pre-registered OAuth clients depending on provider metadata/configuration.
- OpenAI documents issuer identification (RFC 9207) and exact issuer matching for the stable callback.
- OpenAI expects the MCP resource server to validate signature, issuer, audience, expiry and scopes on every request.
- Help Center says configure `offline_access`/refresh-token support; without it ChatGPT may lose access when the initial authorization expires.

**NOT TESTED**
- This repository has not connected to a real ChatGPT workspace.
- No OAuth callback has been exercised.
- No selected provider metadata has been tested by ChatGPT.
- No proof exists that ChatGPT retains or rotates refresh tokens for this future app.
- No evidence exists that two distinct ChatGPT users produce distinct internal user UUIDs in this system.
- No user plan or workspace entitlement is inferred from this evaluation.

Official OpenAI sources: [MCP authentication](https://developers.openai.com/plugins/build/auth), [Connecting custom MCP servers](https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt).

## 4. Decisions and approval state

| Decision | Status | Consequence |
|---|---|---|
| Auth0 first provider candidate | RECOMMENDED | No account/tenant created; requires explicit approval before spike |
| Auth Code + PKCE S256 | RECOMMENDED | No OAuth code implemented |
| JWT dedicated MCP audience | RECOMMENDED | Exact resource mapping still needs provider test |
| RFC 9728 / 8414 discovery | RECOMMENDED | No metadata endpoint implemented |
| Per-user PostgreSQL LOGIN | RECOMMENDED | No roles, secrets or DB schema changed |
| Tenant UUID + tenant membership | RECOMMENDED | No tenant schema or migration created |
| Shared LOGIN + client user_id/GUC/header | REJECTED | Must not be used |
| ZITADEL DCR as documented | NOT RECOMMENDED | Its DCR shared audience behavior conflicts with desired strict resource audience |
| ChatGPT actual compatibility | UNRESOLVED / NOT TESTED | Requires real client test |
| Provider spend/region/plan | UNRESOLVED | No purchase or cloud resource authorized |
| DEC-01 through DEC-05 | UNCHANGED | No approval or modification implied |

## 5. M0 acceptance evidence checklist

| Acceptance criterion | Evidence required | M0 result |
|---|---|---|
| Four providers compared using official docs | Provider evaluation and inline official references | DOCUMENTED; no live tenant tests |
| ChatGPT OAuth requirements explicit | OpenAI current authentication and Help Center docs | DOCUMENTED |
| PostgreSQL routing alternatives evaluated | Current SQL/service inspection and comparison | DOCUMENTED |
| Database identity/RLS preserved | Per-user LOGIN recommendation; shared GUC rejected | RECOMMENDED |
| Token contract precise enough for implementation | Dedicated resource, claims, validation, scopes, errors, lifecycle | DOCUMENTED / RECOMMENDED |
| Tenant migration documented | Backfill preserving project IDs and event history | DOCUMENTED |
| Unresolved product decisions listed | Q-01 through Q-15 | DOCUMENTED |
| Five required documents exist | Git tree at final commit | PENDING |
| Existing tests/Compose acceptance pass | GitHub Actions run on final commit | PENDING |
| GitHub Actions succeeds on final commit | Exact SHA/run conclusion | PENDING |

## 6. M0 exit gate

M0 may be marked complete as a **decision package** when all five documents are committed and existing CI/Compose acceptance passes. It does not mean the product owner approved the recommendations.

M0 does not authorize:
- OAuth/OIDC implementation;
- tenant or database migrations;
- changes to RLS policies;
- provisioning database LOGIN roles or credentials;
- creating an Auth0/Keycloak/ZITADEL/Entra tenant;
- DNS, public HTTPS endpoint, hosting, tunnel, cloud resources or spending;
- merging to main;
- claiming multi-user capability or real ChatGPT connectivity.

The next authorized step requires product-owner answers to Q-01, Q-02, Q-03, Q-04, Q-05, Q-06, Q-07 and Q-09 at minimum.
