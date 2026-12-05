# M0 — Identity Provider and Authorization Server Evaluation

**Status:** RECOMMENDATION ONLY — no provider is APPROVED or configured  
**Repository baseline:** `b315b4c8e5df96c9772d826e5f0008851996bea9`  
**Evaluation date:** 2026-12-06  
**Scope:** Keycloak, Auth0, ZITADEL, Microsoft Entra External ID. No account, tenant, resource, subscription, or deployment was created.

## 1. Executive conclusion

**RECOMMENDED (conditional): Auth0 as the first provider to take into a non-production compatibility spike**, with a dedicated custom API/resource representing this MCP server, Authorization Code + PKCE S256, JWT access tokens, exact resource audience, and CIMD registration if the selected Auth0 tenant/plan supports the required features.

This is not an approval to purchase or create an Auth0 tenant. The recommendation is conditional because:
1. OpenAI's current MCP authentication guidance requires the authorization server to preserve the `resource` parameter and issue a token whose audience identifies the MCP resource.
2. Auth0 has current MCP-specific documentation for CIMD and its Resource Parameter Compatibility Profile. This is stronger evidence of direct MCP client alignment than generic OIDC support.
3. Auth0's current docs describe issuer-bound authorization responses, CIMD feature switches, and PKCE public clients, but this evaluation did not perform a live metadata or ChatGPT login test against an Auth0 tenant. Confirm RFC 9207 behavior, issuer metadata, refresh behavior and plan entitlements before approval.
4. Auth0 is proprietary SaaS with usage/feature-dependent pricing and vendor/data-residency implications that the product owner has not accepted.

**UNRESOLVED:** Final provider selection, region/data residency, commercial plan, whether to use Auth0 as both IdP and AS or federate upstream identities, and whether ChatGPT's target workspace supports the intended OAuth registration profile.

## 2. Evidence and comparison

The following table distinguishes documented capabilities from verified integration behavior. “Documented” means official vendor documentation describes the capability; it does not mean this repository has tested it.

| Criterion | Keycloak | Auth0 | ZITADEL | Microsoft Entra External ID |
|---|---|---|---|---|
| OIDC discovery / stable issuer | Documented realm OIDC discovery; realm issuer is stable when hostname/realm configuration is stable | Documented OIDC discovery and tenant issuer | Documented OIDC discovery and instance/organization model | Documented OIDC discovery; tenant-specific authority |
| Authorization Code + PKCE S256 | Supported; S256 can be enforced per client | Supported for public clients; confirm tenant configuration | Supported; recommended for user-agent/native/web clients | Supported; Microsoft recommends PKCE for public clients |
| Resource-specific token audience | Client scopes/audience mappers and token exchange can shape `aud`; exact RFC 8707 behavior must be configured/tested | Custom API audience; MCP-specific Resource Parameter Compatibility Profile documents `resource` handling | Important limitation: DCR docs state RFC 8707 `resource` is accepted but ignored for dynamically registered clients; DCR clients share project audience | Custom API scopes and audience supported; Microsoft docs describe API resource audience, but exact MCP RFC 8707 echo behavior needs validation |
| Stable `iss, sub` | Yes, realm-scoped identity; realm migration changes issuer | Yes, tenant issuer and subject; tenant/domain strategy must be fixed | Yes, issuer and subject; organization context must not replace app's own tenant authorization | Yes, issuer and subject are tenant/authority scoped; validate exact issuer and tenant mode |
| JWKS / key rotation | Documented OIDC JWKS endpoint; operator manages rotation and availability | Managed signing keys/JWKS; provider-managed rotation | Managed JWKS and signing-key lifecycle | Microsoft-managed signing keys and metadata/JWKS |
| Refresh token rotation / revocation | Refresh tokens and revocation endpoint documented; operational policy is operator-managed | Rotating refresh tokens documented; JWT access tokens are not immediately revocable and remain valid until expiry | Refresh tokens supported; rotation and lifetime configurable; verify client and instance settings | Refresh tokens supported with `offline_access`; refresh token lifetime/policy and sign-in revocation are Microsoft-managed |
| Introspection | OIDC introspection endpoint documented; usually confidential resource-server authentication | Introspection depends on token/API design; JWT custom API access tokens normally locally validated; do not assume universal RFC 7662 introspection | Explicit introspection API documented for JWT and opaque access tokens | Not a general-purpose opaque-token introspection-first product; validate JWT using metadata/JWKS and Microsoft claims |
| Dynamic client registration | OIDC DCR endpoint documented | DCR supported; CIMD support added and documented in 2026 | RFC 7591 DCR documented, but open registration has security implications | CIMD is currently documented as public preview for Entra Agent ID; do not assume production suitability for External ID |
| Account provisioning / recovery | Flexible, self-hosted user federation, required operational ownership | Managed user store, enterprise/social federation and recovery features | Managed user store, organizations, external IdPs and recovery features | Customer identity flows, self-service password reset and external identity options; feature matrix applies |
| Multi-tenant support | Realms provide strong issuer/configuration isolation; app-level tenant model still needed | Organizations and tenant configuration features; organization is not a substitute for application DB tenancy | Organizations/instances; organization claims and DCR organization assignment need care | External tenants are CIAM boundaries; workforce and external-tenant models differ |
| Operational burden | Highest: hosting, database, upgrades, HA, backups, key/secret ops, monitoring | Low infrastructure burden; vendor-managed SaaS, but configuration, quotas and vendor dependency remain | Low-to-medium managed SaaS or self-host options; product/version and hosting mode matter | Low infrastructure burden inside Azure ecosystem; Azure tenant/subscription governance and policy complexity |
| Pricing implications | Software has no license fee under its open-source model; hosting, database, backups, operations and staff are not free | Commercial SaaS; pricing varies by MAU, feature/plan and add-ons; obtain current quote/calculator before approval | SaaS plans/MAU and feature tiers vary; self-host adds infrastructure/operations; obtain current quote | MAU model; official FAQ states first 50,000 MAU in core offer free, premium add-ons billed separately; verify current regional prices |
| ChatGPT MCP evidence | DCR + PKCE are documented building blocks; no direct OpenAI/Keycloak compatibility proof located | Strongest current evidence: Auth0 publishes MCP-specific CIMD and RFC 8707 resource compatibility guidance | Explicit MCP/DCR guidance, but documented DCR audience limitation conflicts with strict per-resource audience isolation unless another supported client-registration path solves it | CIMD for Entra Agent ID is public preview; external identity product fit and production support are not established by that preview |

## 3. Candidate findings

### 3.1 Keycloak

**Evidence:** Keycloak's official OIDC layers document discovery, JWKS, introspection, revocation and dynamic client registration. Its server administration guide documents enforcing PKCE S256. Token exchange and audience configuration are documented.

**Advantages**
- Open source; no per-MAU license charge.
- Full control over realms, clients, identity federation, login policies and deployment location.
- DCR is available, which is relevant to MCP clients.
- OIDC access tokens can be signed JWTs and validated locally using JWKS.

**Risks / costs**
- The operator owns secure hosting, upgrades, HA, database operations, backups, patching, monitoring, email delivery, abuse protection, and key lifecycle.
- Realm-per-tenant increases issuer and administration complexity; realm-per-environment may be simpler, with application tenants managed in PostgreSQL.
- Exact RFC 8707 resource handling and RFC 9207 authorization-response issuer behavior must be tested on the selected release and configuration. Do not infer either from general OIDC support.
- Self-hosting has no license fee but cannot satisfy “zero operating cost” once deployed.

**Recommendation:** Viable fallback when data control and open-source/self-hosting outweigh operational burden. Not preferred for the first compatibility spike unless product owner explicitly prioritizes self-hosting.

Official references: [Keycloak OIDC layers](https://www.keycloak.org/securing-apps/oidc-layers), [Keycloak token exchange and audience](https://www.keycloak.org/securing-apps/token-exchange), [Keycloak server administration / PKCE](https://www.keycloak.org/docs/latest/server_admin/).

### 3.2 Auth0

**Evidence:** Auth0's current MCP-specific guidance describes CIMD registration, PKCE S256, the Resource Parameter Compatibility Profile for the OAuth `resource` parameter, and audience-bound API access tokens. Its documentation also explains that JWT access tokens cannot be revoked immediately and remain valid until expiry. Rotating refresh tokens are documented.

**Advantages**
- Strongest direct MCP-specific evidence among the four candidates in this evaluation.
- Custom API audience gives a clear resource-server boundary.
- CIMD is preferable to unrestricted public DCR where supported; it identifies the OpenAI client through its HTTPS metadata document.
- Managed OIDC/JWKS infrastructure and account recovery reduce operator burden.
- Can federate upstream identity providers while retaining a stable application-facing issuer, subject and token contract.

**Risks / costs**
- Commercial SaaS; exact cost depends on MAU, plan, add-ons and feature entitlements. No plan or price has been approved.
- Resource Parameter Compatibility Profile must be explicitly enabled and verified. Without it, an MCP `resource` request may be treated as an invalid/default userinfo audience.
- CIMD requires tenant feature enablement and, for the current described flow, a controlled HTTPS metadata document/issuer and correct redirect allowlist. Some advanced private-key JWT features require enterprise entitlements; ChatGPT's public-client `none` flow should be preferred if supported.
- JWT access-token revocation is not immediate; mitigate with short TTL, refresh grant revocation and application user-disable/version checks.
- Current Auth0 MCP blog is recent but not equivalent to a tested tenant. Confirm exact feature availability in the chosen subscription and exact issuer-bound response metadata.

**Recommendation:** **RECOMMENDED conditional first choice** for M6-style compatibility proof. Do not create a tenant or incur spend until product-owner approval.

Official references: [Auth0 MCP CIMD integration](https://auth0.com/blog/registering-mcp-clients-with-cimd/), [Auth0 MCP audience issue and resource compatibility profile](https://support.auth0.com/center/s/article/mcp-audience-error-with-auth0), [Auth0 token formats](https://auth0.com/docs/secure/tokens/access-tokens), [Auth0 refresh-token rotation](https://auth0.com/docs/secure/tokens/refresh-tokens/refresh-token-rotation).

### 3.3 ZITADEL

**Evidence:** ZITADEL documents Authorization Code + PKCE, refresh tokens, token introspection, DCR and organization-based identity management. Critically, its DCR documentation explicitly states that RFC 8707 `resource` is accepted but ignored for dynamically registered clients; DCR clients share the audience of the DCR project.

**Advantages**
- Modern OIDC/OAuth implementation and explicit introspection support for JWT and opaque tokens.
- DCR is documented specifically for MCP clients.
- Managed service option reduces infrastructure work; self-hosting is possible but adds operations.
- Organizations and external identity providers support identity federation and organization-level administration.

**Risks / costs**
- DCR's documented shared audience conflicts with the preferred contract of a dedicated canonical MCP resource audience. The documented `azp/client_id` check helps distinguish clients but does not restore a per-resource audience.
- Open DCR is disabled by default; enabling unauthenticated registration requires rate limits, redirect URI restrictions and abuse controls.
- DCR's default project organization and client lifecycle need careful governance.
- Verify whether an alternate supported non-DCR/CIMD route provides the required resource-specific audience and issuer-bound response semantics; do not assume it does.
- SaaS pricing and self-host operational costs require separate evaluation.

**Recommendation:** **NOT RECOMMENDED as the initial provider** unless ZITADEL demonstrates a supported non-DCR route that binds each access token to the exact MCP resource and satisfies OpenAI's current metadata contract. It remains a credible candidate if this limitation is resolved.

Official references: [ZITADEL DCR and its limitations](https://zitadel.com/docs/guides/integrate/dynamic-client-registration), [OIDC endpoints](https://zitadel.com/docs/apis/openidoauth/endpoints), [grant types](https://zitadel.com/docs/apis/openidoauth/grant-types), [token introspection](https://zitadel.com/docs/guides/integrate/token-introspection).

### 3.4 Microsoft Entra External ID

**Evidence:** Microsoft documents OIDC discovery, Authorization Code + PKCE, custom API scopes and resource audiences. Its External ID core offer is MAU-priced, with the first 50,000 MAU free according to the current FAQ; premium add-ons are separately billed. Microsoft's newer CIMD support is documented under Entra Agent ID and is explicitly public preview without SLA, not recommended for production.

**Advantages**
- Strong managed identity platform, account recovery and Microsoft ecosystem integration.
- Custom API scopes/audience and signed access tokens are supported.
- Clear MAU pricing model with a published free core tier.
- Appropriate if the product is explicitly enterprise/customer identity in Microsoft ecosystem.

**Risks / costs**
- Distinguish External ID customer tenants from workforce Entra tenants and from Entra Agent ID features. CIMD preview for Agent ID is not proof of production-grade CIMD support in External ID.
- The current ChatGPT MCP client-registration profile may need DCR, CIMD, or pre-registration; the required combination must be verified for the exact External ID tenant type.
- Microsoft access-token `aud` and scope conventions are API-registration-driven; do not assume the RFC 8707 `resource` parameter is echoed exactly.
- Premium MFA/identity-protection add-ons may be charged beyond the free MAU allowance.
- Tenant-specific authority and account model require a product decision about consumer/customer versus workforce identities.

**Recommendation:** **NOT RECOMMENDED as the first provider for this product's current MCP use case** unless Microsoft ecosystem alignment is a product requirement and the exact External ID OAuth client-registration/resource-audience profile is proven. Strong alternative for Microsoft-centric enterprise customer identity.

Official references: [External ID FAQ/pricing](https://learn.microsoft.com/en-us/entra/external-id/customers/faq-customers), [External ID pricing model](https://learn.microsoft.com/en-us/entra/external-id/external-identities-pricing), [OIDC](https://learn.microsoft.com/en-us/entra/identity-platform/v2-protocols-oidc), [CIMD preview for Entra Agent ID](https://learn.microsoft.com/en-us/entra/agent-id/client-id-metadata-documents).

## 4. Decision matrix and recommendation

| Decision factor | Weight | Auth0 | Keycloak | ZITADEL | Entra External ID |
|---|---:|---|---|---|---|
| Direct ChatGPT MCP profile evidence | Critical | Strong | Mixed; DCR audience caveat | Partial / preview boundary | Partial; CIMD preview boundary |
| Exact resource audience | Critical | Supported with MCP compatibility profile; test | Configurable; test RFC 8707 | DCR documented limitation | Custom API audience; RFC 8707 needs proof |
| Stable user identity | Critical | Strong | Strong | Strong | Strong |
| Low operational burden | High | Strong | Weak | Strong | Strong |
| No recurring provider bill | High | Weak | Software license-free, ops not free | Depends on hosting/plan | Free core MAU tier, add-ons cost |
| Data/control flexibility | Medium | SaaS | Strong | SaaS/self-host | Azure ecosystem |
| Recommendation | — | **Conditional first choice** | Second choice if self-hosting is required | Hold pending audience resolution | Hold pending exact MCP flow validation |

**Decision status**
- **RECOMMENDED:** Auth0 as the first candidate for a controlled, no-production, no-spend compatibility spike.
- **APPROVED:** None.
- **REJECTED:** None permanently. ZITADEL is not recommended for the initial profile because its documented DCR behavior conflicts with resource-specific audience isolation.
- **UNRESOLVED:** Provider approval, commercial plan, region, account model, RFC 9207 behavior, refresh-token behavior from ChatGPT, and exact target-workspace permissions.

## 5. Required provider proof before approval

A provider may be approved only after all of the following are evidenced using its actual discovery documents and a test tenant:
1. Exact stable `issuer`; stable user `sub`; signing algorithm allowlist; JWKS rotation behavior.
2. Authorization Code + PKCE S256, one-time code, exact redirect URI.
3. RFC 9728 Protected Resource Metadata and RFC 8414/OIDC AS discovery work with the target ChatGPT client.
4. RFC 8707 `resource` is preserved from authorization request to token request and bound into the access token audience for this exact MCP resource.
5. The authorization response returns RFC 9207 `iss` on success and error, if the AS advertises support; exact string equality.
6. ChatGPT's chosen registration mechanism (CIMD, DCR, or pre-registered client) works without unsafe open registration.
7. Refresh token/offline_access behavior and reauthentication fallback are tested from ChatGPT, not inferred from provider documentation.
8. Revocation, user disablement and JWT expiry behavior meet an approved revocation SLA.
9. Current pricing, data residency, DPA, support and retention are approved.

## 6. Open approval questions

- Is the product consumer-facing, business-to-business, or internal-workforce? This affects the correct identity product and tenant structure.
- Is SaaS identity hosting acceptable, or is self-hosting/data control a hard requirement?
- What is the acceptable monthly provider cost and active-user scale?
- Which jurisdiction and data-residency constraints apply?
- Is Auth0 acceptable as both issuer and authorization server, or must it federate to a separate corporate IdP?
- Is per-user authorization in ChatGPT required, or will one workspace-admin-managed app be shared? Shared workspace access must never imply shared end-user data identity.

## 7. Source register

Primary current vendor sources are linked inline above. ChatGPT-specific requirements are defined by OpenAI's [MCP authentication guide](https://developers.openai.com/plugins/build/auth) and [custom MCP connection guide](https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt). Product prices are intentionally not quoted as fixed numbers because plans, regions and add-ons change; obtain a dated quote/calculator output before purchase.
