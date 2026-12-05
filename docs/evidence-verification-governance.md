# Evidence Verification Governance

**Status:** RECOMMENDED product policy; NOT IMPLEMENTED. Existing evidence behavior must remain unchanged in this milestone.  
**Baseline:** 4c32d81389d18f7115009dba88e1b6d49ca26198

## 1. Executive recommendation

**RECOMMENDED:** configurable verification policy per project, with independent verification as the default for evidence used to complete tasks, approve consequential decisions, or support formal project outcomes.

Ordinary execution stays simple:
- Project OWNER/EDITOR can submit evidence.
- Submission creates UNVERIFIED or USER_REPORTED; it is not approval.
- A separately assigned reviewer verifies or rejects evidence.
- Submitter cannot verify their own evidence for VERIFIED status.
- Reviewer need not have general project edit rights.
- Low-assurance reference material may use a documented lighter policy, but self-verification must never be represented as independent approval.

This recommendation changes no current database function, MCP tool, RLS policy, or evidence status transition.

## 2. Current implementation facts

Verified against sql/0001_migration.sql and src/project_manager/service.py:
- Evidence statuses are UNVERIFIED, USER_REPORTED, VERIFIED and REJECTED.
- Records include creator, verifier, verified timestamp and method.
- Registration is restricted to OWNER/EDITOR and initializes evidence as UNVERIFIED or USER_REPORTED with verifier fields empty.
- Verification runs through pm.verify_evidence and require_verifier_identity().
- pm.database_identities distinguishes RUNTIME and VERIFIER capability identities.
- The database function currently allows a verifier actor with project OWNER or EDITOR membership.
- It does not enforce verifier_user_id != evidence.created_by.
- The service uses PM_VERIFIER_DSN for verification but falls back to PM_RUNTIME_DSN if unset.
- Separate database capability does not guarantee independent human review.
- No evidence behavior was changed in this milestone.

## 3. Verification models compared

| Model | Trust | Friction | Strength | Weakness | Recommendation |
|---|---|---|---|---|---|
| Self-verification | Low | Lowest | Simple for personal notes | Submitter approves own claim; weak assurance | Not for VERIFIED evidence |
| Independent project reviewer | High | Low-medium | Separation of duties with project context | Requires reviewer assignment | Default for consequential evidence |
| Tenant-level reviewer | Medium-high | Medium | Shared reviewer pool | Can overreach; may lack project context | Optional only with explicit project grant |
| Configurable project policy | High/adaptable | Medium | Assurance proportional to risk | Policy and audit complexity | **Recommended framework** |

## 4. Proposed evidence lifecycle

These actions are distinct:
1. **Submission:** OWNER/EDITOR records type, description, optional URI and provenance. Submission does not mean URI is trustworthy and does not set VERIFIED.
2. **Validation:** automated or human checks establish accessibility, structure, relevance and authenticity for the declared method. Validation is not approval.
3. **Approval:** authorized independent reviewer records positive decision, method, rationale, timestamp and identity. VERIFIED is set only when policy is satisfied.
4. **Rejection:** reviewer records negative decision and reason. REJECTED does not delete the submission.
5. **Revocation:** later invalidation creates a new immutable revocation/superseding event. Never erase original approval.

A future implementation may need separate verification-attempt records to preserve multiple reviews, appeals, re-verification and revocation. This is not an M1 schema change.

## 5. Reviewer authorization and no self-verification

A reviewer is a human identity with an explicit project/evidence grant. The grant should record project_id, reviewer_user_id, granting actor, scope, active/revoked state, effective/expiry timestamps, reason and audit event.

A reviewer may also be OWNER or EDITOR, but reviewer permission is separate. Reviewer should read evidence and necessary context without gaining general edit permission.

For VERIFIED approval require:
- reviewer identity is active;
- active explicit reviewer grant;
- reviewer is an active member of same tenant and project;
- reviewer is not the evidence submitter;
- evidence remains eligible and is not superseded/revoked;
- expected project sequence/version is current;
- method and decision rationale are present.

If no independent reviewer is available, evidence remains USER_REPORTED/UNVERIFIED or uses an explicitly labelled lower-assurance outcome. It must not be silently promoted to VERIFIED by the submitter.

## 6. Policy levels

| Policy | Submission | Verification | Intended use |
|---|---|---|---|
| INFORMAL_REFERENCE | OWNER/EDITOR | Optional review; no VERIFIED claim without reviewer | Links and context |
| INDEPENDENT_REVIEW | OWNER/EDITOR | Separate reviewer; submitter != reviewer | Default for completion proof and decisions |
| DUAL_REVIEW | OWNER/EDITOR | Two distinct reviewers, neither submitter | High consequence / regulated work |
| EXTERNAL_ATTESTATION | OWNER/EDITOR | Authorized external reviewer or attestation | Contractual/external acceptance |

Product owner must decide whether policies are configurable in first release or all projects use INDEPENDENT_REVIEW. Recommended default: INDEPENDENT_REVIEW for completion proof and INFORMAL_REFERENCE for non-approval material.

## 7. Tenant-level reviewer pool

Tenant reviewer pools may improve availability but must not create tenant-wide project access:
- A tenant reviewer needs explicit project grant before seeing project evidence.
- Tenant admin is not automatically a reviewer.
- Cross-tenant reviewers are not supported initially.
- Revoking tenant membership invalidates reviewer grants through the active-membership predicate.
- Reviewers can inspect provenance and prior decisions but cannot rewrite submission history.

## 8. Audit requirements

Every transition is append-only and attributable:
- submission: submitter, tenant, project, evidence ID, timestamp, provenance, correlation/idempotency ID;
- validation: validator identity/type, checks, result and relevant evidence digest;
- approval/rejection: reviewer, reviewer grant, method, rationale, timestamp, prior/resulting status;
- revocation: actor, reason, prior approval reference, timestamp and superseding event;
- reviewer grant/revocation: granting actor, target reviewer, scope, reason and lifecycle;
- denied attempts: actor, operation, denial category and correlation ID without leaking sensitive content.

Current project event history should continue to record evidence changes. Future governance must append, not rewrite or delete historical events.

## 9. Implementation boundary

Not part of this milestone:
- no reviewer tables or role changes;
- no modification to pm.verify_evidence;
- no change to evidence RLS, triggers, statuses or service methods;
- no new MCP tools;
- no automatic evidence verification.

M1 should establish tenant isolation while preserving current evidence behavior. Implement evidence governance separately after tenant membership/project authorization exists and receives explicit approval.

Related: [Product decisions](product-architecture-decisions.md), [Authorization model](tenant-and-project-authorization-model.md), [M1 specification](m1-implementation-specification.md).
