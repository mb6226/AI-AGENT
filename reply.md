# Independent Adversarial Architecture Review
## AI Project Manager

**Review type:** Independent principal-engineer design review  
**Review posture:** Adversarial; failure-oriented  
**Scope:** Project Charter v0.1, Proposed Technical Architecture v0.1, Corrected Technical Architecture v0.2, and the focused technical correction described in the latest conversation  
**Review status:** DESIGN REVIEW — NOT IMPLEMENTATION VERIFICATION  
**Overall verdict:** NOT READY FOR IMPLEMENTATION OF THE FULL PROPOSED VERTICAL SLICE  
**Production readiness:** NOT READY  
**Restricted POC readiness:** CONDITIONALLY NOT READY — minimum design corrections required first

---

# A. Independent Verdict and Numerical Score

## A1. Overall score

| Area | Score | Assessment |
|---|---:|---|
| Product and governance model | 7/10 | Clear principles, but owner decisions remain open |
| Append-only and audit integrity | 4/10 | Immutable records and mutable lifecycle state are not separated consistently |
| Database integrity | 4/10 | Composite-FK strategy is directionally correct, but the complete relationship inventory and deletion model are not proven |
| Agent contracts and authorization | 5/10 | Strict schemas are proposed, but semantic validation and runtime authorization remain separate unresolved mechanisms |
| Concurrency and distributed execution | 4/10 | Fencing and approval protocols are described, but important races remain at database and external-provider boundaries |
| Scheduling correctness | 6/10 | Dependency equations are correct; production calendar semantics and solver implementation are incomplete |
| Historical reconstruction | 4/10 | Bitemporal concepts exist, but timestamp cutoffs and cross-aggregate snapshot consistency remain underspecified |
| POC scope and testability | 4/10 | The proposed vertical slice combines too many independent guarantees before the foundational ones are proven |

**Overall architecture score: 43/100.**

This is a design-quality assessment, not a measured implementation-quality score. The score reflects the architecture as evidenced by the available documents and conversation. It is not a probability that the product will succeed.

## A2. Direct verdict

**The architecture is not yet genuinely ready for the proposed restricted POC.**

The problem is not that every architectural idea is wrong. Several important directions are sound:

- project-scoped composite foreign keys;
- aggregate transition versioning;
- immutable domain events;
- worker fencing tokens;
- approval binding to a specific external-operation payload;
- evidence-linked health assessments;
- bitemporal reconstruction;
- explicit scheduling constraints.

However, these are currently a mixture of proposed mechanisms, incomplete protocols, and assumptions about database or provider behavior.

The most serious remaining issue is that the architecture sometimes treats a local database guarantee as though it also guarantees a distributed external outcome. It does not.

A fencing token can protect a database write if every write path validates it atomically. It cannot independently prevent an already-running process from sending a request to GitHub.

An approval can be consumed atomically with a dispatch intent. That does not make the external request exactly-once.

An append-only event table can preserve history. It does not make mutable approval, health, evidence, or operation records historically reconstructable unless their state changes are also recorded and their current projections are separated from the immutable history.

These are fundamental design distinctions. They should be resolved before implementing the larger vertical slice.

---

# B. Critical Defects That Remain Unresolved

## CRIT-01 — Append-only history is not consistently separated from mutable operational state

**Severity:** CRITICAL  
**Status:** PROPOSED / INCOMPLETE

The architecture describes immutable history while also requiring lifecycle changes to records such as:

- health overrides;
- approvals;
- external operations;
- outbox delivery records;
- evidence status;
- report generation state;
- worker execution state.

A record cannot simultaneously be an immutable historical fact and a mutable representation of its current lifecycle unless the architecture explicitly separates the two.

For example, an approval may transition through:

`PENDING → APPROVED → CONSUMED`

If the approval row is updated in place, the original approval state and the exact transition history are not inherently preserved.

The same issue applies to an external operation that changes from `AUTHORIZED` to `EXECUTING`, then `UNVERIFIED`, and finally `SUCCEEDED`.

### Required correction

Use two distinct models:

1. **Immutable records:** original decisions, commands, events, evidence versions, operation intents, and state-transition history.
2. **Mutable projections:** current status, current lease, current effective health, current delivery state, and current operation state.

Recommended treatment:

| Domain | Immutable history | Mutable projection |
|---|---|---|
| Health | Assessment records, override commands, override events | Effective health status |
| Approval | Approval decision and approval lifecycle events | Current approval state |
| Domain events | Original event payload and metadata | Aggregate state projection |
| Evidence | Original evidence content/version and supersession events | Current evidence usability |
| Reports | Report snapshot and its input watermark | Generation job status |
| External operations | Operation intent and immutable attempts | Current operation status |
| Outbox | Immutable message identity and payload | Delivery/retry status |
| Worker execution | Attempt history and fencing-token changes | Current lease and execution status |

Do not update or delete the historical records to represent later state.

### Acceptance evidence

A test must:

1. Create an approval.
2. Approve it.
3. Consume it.
4. Revoke or expire a separate approval.
5. Query the original approval history.
6. Reconstruct the state at each transition.
7. Demonstrate that no historical record was overwritten.

The same principle must be tested for health overrides, evidence supersession, external operations, and report snapshots.

---

## CRIT-02 — Event ordering is not yet a complete historical consistency protocol

**Severity:** CRITICAL  
**Status:** PROPOSED / INCOMPLETE

The corrected event model proposes:

- aggregate version;
- event index;
- global commit position;
- event ordinal;
- recorded timestamp;
- valid timestamp.

This is a reasonable foundation, but a global position alone does not solve all historical consistency problems.

### Problem 1: A timestamp is not a reliable commit-order watermark

A transaction may record a timestamp before it commits.

Another transaction may commit first or later, depending on locking and transaction duration.

Consequently, a query such as:

`WHERE recorded_at <= :historical_time`

does not necessarily mean:

“Include exactly the facts that were committed and visible at that historical time.”

A transaction could have assigned an earlier timestamp but committed after the requested cutoff.

### Problem 2: A global position is not automatically a consistent project snapshot

A project report may read:

- project state;
- tasks;
- milestones;
- decisions;
- risks;
- health assessments;
- evidence links;
- external synchronization records.

If these are read independently while events are being committed, the report may combine states that never existed together.

For example:

- a task is read after its completion transition;
- its evidence link is read before the evidence transaction becomes visible;
- the report therefore sees a completed task without the evidence that justified completion.

### Required correction

Use a project-wide snapshot watermark.

Every report must pin:

- `project_id`;
- a committed global event watermark;
- the database snapshot or equivalent consistent read boundary;
- the selected baseline version;
- the ruleset and algorithm versions;
- the evidence snapshot or evidence watermark;
- the external-source synchronization watermark;
- the report generation time.

The authoritative historical query must use a committed event position, not merely a wall-clock timestamp.

For exact historical reconstruction by wall-clock time, the architecture must define how that time maps to a committed database watermark. This is database-specific and cannot be assumed portable.

### Acceptance evidence

Run concurrent transactions that:

- update task state;
- attach evidence;
- update project health;
- generate a report.

Demonstrate that every report corresponds to one consistent committed watermark and never combines partially visible state.

---

## CRIT-03 — Exactly-once external execution is not guaranteed

**Severity:** CRITICAL  
**Status:** PROPOSED / INCOMPLETE

The approval and external-operation protocol improves safety, but it does not eliminate the fundamental uncertainty of distributed network operations.

Consider this sequence:

1. The dispatcher claims an operation.
2. The database records the attempt.
3. The dispatcher sends a GitHub request.
4. GitHub performs the write.
5. The dispatcher process crashes before recording the response.

The local system cannot infer whether the external write succeeded.

The operation is ambiguous.

The same uncertainty exists if:

- the request reaches the provider but the response is lost;
- the provider succeeds but read-back verification fails;
- the dispatcher loses its lease while a request is already in flight;
- the process crashes after receiving a successful response but before committing the success state.

### Required correction

The architecture must explicitly state:

**Exactly-once remote execution cannot be guaranteed by local database transactions alone.**

The strongest generally available design is:

- durable operation intent;
- unique local operation identity;
- immutable attempt records;
- single active dispatcher lease;
- provider idempotency key where officially supported;
- provider-side read-back and reconciliation;
- explicit `UNVERIFIED` state for ambiguous outcomes;
- no automatic second operation while the first outcome remains unresolved.

If the provider does not offer a reliable idempotency mechanism or sufficiently strong read-after-write reconciliation, the system must accept that some operations require manual resolution.

### Acceptance evidence

Simulate crashes:

- before request transmission;
- after request transmission;
- after provider success;
- after response receipt;
- before local success commit.

Demonstrate that no ambiguous operation silently becomes `FAILED` or is blindly reissued as a new operation.

---

## CRIT-04 — Database integrity is not proven by a proposed composite-FK checklist

**Severity:** CRITICAL  
**Status:** PROPOSED / INCOMPLETE

The corrected architecture identifies many important project-scoped tables and proposes composite foreign keys.

However, a list of expected constraints is not equivalent to a complete relational schema.

The architecture still needs a table-by-table, column-by-column constraint inventory.

The following relationships require explicit treatment:

| Relationship | Required enforcement |
|---|---|
| Deliverable → Objective | Composite project-scoped FK |
| Task → Milestone, if direct relationship is supported | Composite project-scoped FK |
| Task dependency → predecessor task | Composite project-scoped FK |
| Task dependency → successor task | Composite project-scoped FK |
| Milestone-task link → Milestone | Composite project-scoped FK |
| Milestone-task link → Task | Composite project-scoped FK |
| Evidence observation → Evidence artifact | Composite project-scoped FK |
| Claim revision → Claim | Composite project-scoped FK |
| Claim-evidence link → Claim revision | Composite project-scoped FK |
| Claim-evidence link → Evidence observation | Composite project-scoped FK |
| Criterion evaluation → Acceptance criterion | Composite project-scoped FK |
| Health assessment → Baseline | Composite project-scoped FK |
| Health assessment → Input snapshot | Composite project-scoped FK |
| Health assessment evidence → Assessment | Composite project-scoped FK |
| Health assessment evidence → Evidence | Composite project-scoped FK |
| Health override → Assessment | Composite project-scoped FK |
| External operation → Approval | Composite project-scoped FK |
| Agent message → Agent execution | Composite project-scoped FK |
| Report item → Report | Composite project-scoped FK |

Any omitted relationship remains a potential cross-project integrity defect.

### Important nullable-FK issue

A composite FK containing a nullable reference may not be checked when one of its columns is null, depending on the database's match semantics.

For example:

`(project_id, baseline_id)`

where `project_id` is non-null and `baseline_id` is nullable.

A null baseline is a valid optional relationship, but the schema must make that intentional.

Do not rely on an application check to compensate for an accidentally nullable relationship.

### Polymorphic references

Generic references such as:

`entity_type + entity_id`

cannot be protected by an ordinary FK to several unrelated tables.

This affects potential structures such as:

- report items;
- risk links;
- decision links;
- generic evidence links;
- generic event aggregate references.

The architecture must either:

1. replace them with typed link tables; or
2. introduce a shared entity registry with enforceable project-scoped identity.

Otherwise, those relationships remain application-only.

### Project-to-baseline circular reference

The proposed relationship:

`projects.current_baseline_id → schedule_baselines.id`

must be constrained by both project identity and baseline identity.

The intended relationship is:

`FOREIGN KEY (projects.id, projects.current_baseline_id) REFERENCES schedule_baselines(project_id, id)`

This requires the referenced baseline key to be unique.

The circular dependency must also be compatible with the selected database's constraint-deferral behavior.

Do not assume every database supports deferred constraints in the same way.

An alternative is a dedicated `project_baseline_selection` table, which avoids the circular pointer.

### Deletion behavior is missing as a complete policy

A relational FK does not, by itself, define the product's retention policy.

The architecture must specify deletion behavior for:

- projects;
- tasks and milestones;
- evidence;
- claims;
- approvals;
- reports;
- event history;
- external operations;
- users and memberships.

Historical records should not disappear because a parent operational record is deleted.

Use restrictive deletion for retained history, explicit archival or tombstone transitions, and a separate controlled retention workflow for legally required deletion.

---

## CRIT-05 — The POC scope is too broad to isolate foundational correctness

**Severity:** CRITICAL  
**Status:** PROPOSED

The proposed vertical slice includes:

- project and task management;
- four dependency types;
- scheduling;
- evidence;
- claims;
- acceptance criteria;
- health assessments;
- event and outbox processing;
- worker fencing;
- approvals;
- fake external provider execution;
- ambiguity recovery;
- historical reconstruction.

That is too much for the first proof of correctness.

If the POC fails, it will be difficult to identify whether the failure came from:

- event consistency;
- relational integrity;
- scheduling;
- agent contracts;
- worker execution;
- approval semantics;
- external-operation recovery;
- historical reconstruction.

### Required correction

Split the POC into independent proof stages.

The first stage must prove only:

1. project-scoped database integrity;
2. atomic aggregate transition and event persistence;
3. immutable history;
4. deterministic reconstruction from events;
5. strict command/proposal validation.

Only after those guarantees are demonstrated should scheduling, agent execution, approvals, and external-operation recovery be added.

---

# C. High-Severity Defects and Implementation Risks

## HIGH-01 — Fencing tokens do not protect every possible write path automatically

**Status:** PROPOSED / INCOMPLETE

The proposed lease acquisition uses a conditional update and increments a fencing token.

That is correct as a starting pattern.

However, the token must be checked in the same database transaction as every protected state mutation.

A dangerous sequence is:

1. Worker A checks token 5.
2. Worker A pauses.
3. Lease expires.
4. Worker B acquires token 6.
5. Worker A resumes and writes using the earlier authorization result.

This is a time-of-check/time-of-use race.

### Required correction

Every protected write must:

- lock or conditionally update the execution row;
- validate the current token;
- validate the current lease owner;
- validate lease expiry using database time;
- perform the domain mutation in the same transaction;
- reject stale tokens.

Workers must not possess direct write access to protected business tables.

The domain service must be the enforcement point.

A fencing token is useful only if all relevant sinks enforce it.

---

## HIGH-02 — Dispatcher fencing cannot stop an already-issued external request

**Status:** PROPOSED / INCOMPLETE

Suppose dispatcher A has token 10 and sends a request.

Its lease expires while the provider is processing the request.

Dispatcher B obtains token 11.

The database can reject dispatcher A's later local update.

But the provider may still execute A's request.

The new fencing token does not retroactively revoke the network request.

### Required correction

Use:

- one durable operation identity;
- one active local dispatch attempt;
- provider idempotency where supported;
- provider-side reconciliation;
- explicit ambiguous status;
- no second operation while the first remains unresolved.

A local lease is not a substitute for provider-side idempotency.

---

## HIGH-03 — Approval consumption and execution need a stronger crash protocol

**Status:** PROPOSED / INCOMPLETE

Consuming approval atomically with a durable dispatch intent is the correct boundary.

However, the architecture must distinguish:

- authorization approved;
- operation intent persisted;
- dispatch attempt created;
- request sent;
- provider outcome received;
- outcome verified.

These are different facts.

### Required correction

Approval becomes `CONSUMED` when the transaction that creates the durable dispatch intent commits.

It does not become consumed merely because a user clicks Approve.

It does not wait until the provider returns success.

After consumption:

- the same operation may be reconciled or retried only under the same payload and operation identity;
- a changed payload requires a new approval;
- a second operation cannot reuse the same approval;
- an ambiguous outcome must be reconciled before another attempt.

The approval lifecycle itself must be historically preserved.

---

## HIGH-04 — JSON Schema strictness does not establish semantic validity or authorization

**Status:** PROPOSED / INCOMPLETE

Strict JSON Schema is necessary, but it is not sufficient.

Potential weaknesses include:

- generic operation payloads;
- incomplete nested `additionalProperties: false`;
- overlapping `oneOf` branches;
- operation-specific required fields missing;
- invalid combinations of otherwise valid fields;
- unsupported schema versions;
- stale expected entity versions;
- unvalidated UUID, date-time, or URI formats;
- format validators running in annotation-only mode.

JSON Schema `format` is not guaranteed to be enforced as a validation assertion by every validator configuration.

### Required correction

The runtime must perform separate checks:

1. Structural schema validation.
2. Schema-version validation.
3. Cross-field semantic validation.
4. Project-scope validation.
5. Entity-version validation.
6. Runtime authorization.
7. Domain transition validation.

A schema-valid proposal is not necessarily authorized.

For example, a proposal can be perfectly valid JSON and still attempt to modify a project the agent is not authorized to access.

The runtime authorization check must use the authenticated principal, project membership, role, capability, operation, resource, policy version, and current state.

---

## HIGH-05 — The proposed production scheduler is not yet an implementation specification

**Status:** PROPOSED

The dependency equations are mathematically sound.

However, the calendar-aware production solver still depends on undefined behavior.

Missing or incomplete details include:

- what happens when a task starts outside working hours;
- whether finish times are inclusive or exclusive;
- how split shifts are represented;
- holiday and exception precedence;
- daylight-saving transitions;
- ambiguous local times;
- nonexistent local times;
- which calendar governs negative lag;
- which calendar governs positive working-time lag;
- calendar version pinning;
- time-zone database version pinning;
- treatment of zero-duration tasks;
- treatment of missing or uncertain duration;
- deterministic solver tie-breaking;
- solver timeout and infeasibility reporting.

These are not minor implementation details. They can change the calculated schedule.

---

## HIGH-06 — Historical reconstruction needs deterministic schema evolution

**Status:** PROPOSED / INCOMPLETE

The architecture proposes retaining original event payloads and using versioned schemas.

It does not yet fully specify deterministic replay across schema evolution.

A historical event may have been written under schema version 1 while the current application uses version 4.

If replay silently uses current business logic or a non-deterministic migration, the reconstructed state may differ from the original state.

### Required correction

Every event must retain:

- original schema version;
- original payload;
- immutable payload hash;
- event type;
- deterministic upcasting or migration version;
- algorithm version where calculation is involved.

Historical replay must never rewrite the original event.

Upcasters must be deterministic and version-controlled.

---

## HIGH-07 — External evidence freshness is not sufficiently integrated into report consistency

**Status:** PROPOSED / INCOMPLETE

A report can be internally consistent and still be wrong about GitHub.

For example:

- project events are current;
- GitHub synchronization is delayed;
- a pull request has already been closed externally;
- the report uses an older synchronization result.

The report needs to distinguish internal project-state time from external-source observation time.

### Required correction

Every external evidence observation must include:

- provider;
- external resource identity;
- provider version or ETag where available;
- observed timestamp;
- synchronization watermark;
- retrieval result;
- verification status;
- freshness policy.

A report must state when external evidence is stale or unverified.

---

# D. Incorrect or Overstated Claims in Previous Architecture Documents

The following claims should not be accepted as demonstrated guarantees.

| Claim or implication | Why it is overstated | Correct interpretation |
|---|---|---|
| “Events are append-only, therefore history is immutable.” | Mutable projections, approval state, override state, and delivery state may still be overwritten. | Immutable event history and mutable current-state projections must be separate. |
| “Fencing tokens prevent stale workers from writing.” | Only true when every protected write validates the token atomically. | Fencing is a protocol enforced by every protected sink. |
| “A dispatcher lease prevents duplicate external execution.” | A request already in flight can outlive the lease. | A lease prevents some local concurrency; provider idempotency and reconciliation are still required. |
| “Approval consumption prevents replay.” | It prevents reuse only if operation binding and uniqueness constraints are enforced. | Approval must be uniquely bound to one immutable operation payload and operation identity. |
| “The outbox guarantees reliable external execution.” | The outbox guarantees durable local intent, not successful remote execution. | Outbox delivery is normally at-least-once; remote effects require idempotency or reconciliation. |
| “Composite FKs prevent cross-project references.” | Only relationships actually covered by composite FKs are protected. | A complete schema-level FK inventory is required. |
| “Strict JSON Schema validates agent proposals.” | It does not establish runtime authorization or every cross-field invariant. | Schema validation and semantic authorization are separate gates. |
| “The scheduler supports all dependency types.” | Equations alone do not define calendar semantics or solver behavior. | Mathematical relationships are specified; production scheduling behavior is not yet implementation-ready. |
| “Historical reconstruction is deterministic.” | A global position does not automatically provide consistent multi-aggregate snapshots or deterministic schema evolution. | Replay requires a pinned watermark, consistent snapshot, immutable inputs, and versioned deterministic transformations. |
| “Health assessments are historically reproducible.” | Storing a ruleset name and input JSON is not enough if evidence, baseline, algorithm, or override history can change. | All inputs and versions must be immutable and linked to the assessment. |
| “Reports can be regenerated from project state.” | Current state may not preserve the exact historical evidence and calculation inputs. | Historical reports must pin the input snapshot, evidence watermark, baseline, and algorithm versions. |
| “The vertical slice proves the architecture.” | A successful happy-path demo does not prove crash safety or race resistance. | Fault-injection and concurrency acceptance tests are mandatory. |

The most important correction is linguistic as well as technical:

**A design that specifies a safety mechanism has not yet demonstrated that the safety property holds.**

---

# E. Concrete Corrections Required Before Implementation

## E1. Establish one authoritative state/history model

For every domain entity, document:

- immutable identity;
- mutable current-state projection;
- immutable state-transition history;
- event ordering;
- versioning;
- allowed transitions;
- deletion and retention policy.

Do not let one table ambiguously serve as both historical record and current projection.

## E2. Produce a complete relational constraint inventory

For every table, provide:

- primary key;
- unique constraints;
- foreign keys;
- nullability;
- check constraints;
- deletion behavior;
- project-scope guarantee;
- whether the guarantee is database-enforced or application-only.

The inventory must include every project-scoped relationship, not only the examples in the correction.

All project-scoped references must be tested with deliberately mismatched project IDs.

## E3. Resolve the event and snapshot model

The event model should use:

- aggregate version;
- event index;
- immutable event identity;
- globally ordered committed position;
- event ordinal within a commit;
- valid time;
- recorded time;
- schema version;
- immutable payload hash.

A single aggregate transition may emit multiple events under one aggregate version.

The global position must be committed atomically with the state transition and event records.

Reports must pin a consistent project-wide watermark.

Wall-clock timestamps must not be treated as a substitute for a committed event watermark.

## E4. Separate immutable health and approval history

Health assessments must preserve:

- ruleset version;
- baseline identity and version;
- input snapshot;
- snapshot hash;
- calculation algorithm version;
- calculation timestamp;
- explanation;
- triggering event;
- supporting and contradicting evidence;
- override history.

Approval history must preserve:

- requester;
- approver;
- authority snapshot;
- approval policy version;
- approved payload hash;
- expiry;
- approval decision;
- consumption event;
- revocation or cancellation event.

Current effective state should be a projection.

## E5. Complete agent contracts

Every proposal family must have:

- its own strict envelope;
- an operation discriminator;
- an operation-specific payload schema;
- explicit required fields;
- nested strictness;
- schema version;
- expected entity version;
- project identity;
- evidence references where relevant;
- explicit rejection conditions.

The runtime must separately enforce authorization and semantic rules.

Do not allow agents direct database mutation privileges.

## E6. Complete the distributed execution protocol

Document every crash boundary for:

- worker claim;
- lease renewal;
- proposal staging;
- proposal validation;
- domain transaction;
- approval consumption;
- dispatch intent creation;
- external request transmission;
- provider response;
- provider read-back;
- local success commit.

For each boundary, define:

- durable state;
- retry behavior;
- idempotency behavior;
- recovery action;
- ambiguity handling;
- operator intervention requirements.

## E7. Complete the scheduling contract

Before production scheduling, define:

- time representation;
- task calendar model;
- lag semantics;
- calendar ownership;
- local-time interpretation;
- daylight-saving behavior;
- working-time arithmetic;
- cycle feasibility;
- solver termination behavior;
- deterministic output policy;
- baseline and forecast versioning.

## E8. Define the historical report contract

Every historical report must pin:

- project event watermark;
- consistent database snapshot;
- evidence watermark;
- external synchronization watermark;
- schedule baseline;
- health ruleset;
- calculation algorithm;
- schema/upcaster versions;
- time-zone database version where calendar calculations matter.

A report without these references must not be represented as historically reproducible.

---

# F. POC Readiness Assessment

## F1. Is the current proposed vertical slice ready?

**No.**

The proposed vertical slice still contains unresolved foundational details.

| Blocker | Why it blocks the POC |
|---|---|
| No final append-only/projection boundary | Cannot prove historical integrity |
| No complete database constraint inventory | Cannot prove project isolation |
| No committed snapshot-watermark contract | Cannot prove consistent reports |
| No complete crash/recovery state machine | Cannot safely test distributed execution |
| No finalized schema/semantic validation boundary | Cannot prove proposal safety |
| No selected database for the POC | Cannot test real FK, locking, and transaction semantics |
| No explicit single-user security boundary | Cannot define the POC authorization model |
| No finalized calendar semantics | Cannot claim scheduling correctness beyond a narrow model |

The five owner decisions DEC-01 through DEC-05 remain open. This review does not resolve them.

## F2. Smallest safe POC

The smallest useful POC should prove the system's core integrity before introducing external writes or multiple workers.

### POC Stage 1 — Transactional project state and immutable history

Scope:

- one isolated project;
- one authenticated test actor;
- project-scoped tasks;
- one aggregate transition;
- multiple domain events per transition;
- immutable event storage;
- current-state projection;
- database-enforced project-scoped foreign keys;
- deterministic replay;
- strict command/proposal validation.

Explicit exclusions:

- live GitHub writes;
- multi-user collaboration;
- background monitoring;
- autonomous external operations;
- production scheduling;
- production health overrides;
- production deployment.

A temporary technical stack may be selected solely for this isolated POC, but that must not be represented as resolution of DEC-02 or as the final architecture decision.

### POC Stage 2 — Scheduling proof

Scope:

- fixed elapsed-time task durations;
- one project calendar;
- UTC-based arithmetic;
- all four dependency types;
- explicit signed lag;
- cycle feasibility tests;
- immutable schedule calculation inputs and outputs.

This stage must not claim production calendar support.

### POC Stage 3 — Agent and worker safety

Scope:

- strict operation-specific proposal schemas;
- runtime authorization;
- expected-version validation;
- worker lease;
- fencing token;
- stale worker rejection;
- idempotent proposal application.

### POC Stage 4 — Approval and fake external provider

Scope:

- immutable approval binding;
- one operation identity;
- durable dispatch intent;
- fake provider;
- simulated timeout;
- simulated process crash;
- reconciliation;
- duplicate-attempt detection.

No real GitHub credentials or writes are needed to prove this stage.

## F3. Exact evidence required for critical guarantees

| Guarantee | Required evidence |
|---|---|
| Multiple events per transition | Database test showing two different event indexes under one aggregate version are accepted |
| Duplicate event prevention | Unique constraint rejects duplicate event identity/index |
| Atomic transition | Injected failure proves state, version, event, and outbox all roll back together |
| Project isolation | Cross-project FK attempts fail at the database layer |
| Baseline isolation | Project cannot point to another project's baseline |
| Immutable history | Attempts to update/delete historical records are rejected or blocked by permissions |
| Health reconstruction | Historical assessment reproduces from pinned ruleset, inputs, evidence, and baseline |
| Approval history | All approval lifecycle transitions are reconstructable |
| Strict schema | Invalid nested fields and unsupported versions are rejected |
| Runtime authorization | Structurally valid but unauthorized proposals are rejected |
| Stale proposal protection | Old expected entity version is rejected |
| Worker fencing | Worker with token N cannot mutate state after token N+1 is active |
| External ambiguity | Crash after provider success does not create an unverified second operation |
| Approval replay protection | One approval cannot authorize two distinct operation identities |
| Schedule equations | Numerical tests for FS, SS, FF, and SF |
| Cycle feasibility | Both feasible and infeasible cyclic examples produce the expected result |
| Historical reconstruction | “Known at the time” differs correctly from later-corrected historical truth |
| Report consistency | Concurrent changes cannot produce a mixed-watermark report |

**No evidence in the reviewed material establishes that these tests have been executed. They are required future acceptance tests, not passed tests.**

---

# G. Prioritized Implementation Sequence

This sequence is a technical recommendation, not an approved delivery schedule.

| Priority | Step | Required outcome | Exit condition |
|---|---|---|---|
| P0 | Freeze the architecture contract | Resolve immutable history versus mutable projections | Every mutable lifecycle has an immutable history model |
| P0 | Complete database relationship inventory | Enumerate every project-scoped FK and deletion rule | No undocumented project-scoped relationship remains |
| P0 | Finalize event and snapshot semantics | Establish committed ordering and consistent project watermark | Concurrent reconstruction tests are specified |
| P0 | Define POC database and isolation assumptions | Select a temporary test implementation without resolving DEC-02 permanently | Real database constraints can be exercised |
| P1 | Implement transactional aggregate/event core | Atomic state, event, and outbox writes | Fault-injection tests pass |
| P1 | Implement historical replay | Deterministic reconstruction from pinned watermark | Historical tests pass |
| P1 | Implement strict proposal validation | Operation-specific schema and semantic validation | Invalid and stale proposals are rejected |
| P2 | Implement scheduling POC | Four dependency types and cycle feasibility | Numerical test suite passes |
| P2 | Implement worker fencing | Stale workers cannot apply results | Concurrency tests pass |
| P3 | Implement approval and fake-provider protocol | Safe handling of approval, dispatch, and ambiguity | Crash-boundary tests pass |
| P4 | Reassess architecture against production needs | Identify remaining production-specific decisions | Separate production review completed |

Do not start with the entire multi-agent vertical slice.

The highest-value first implementation is the transactional state and event core.

---

# H. Traceability Matrix — Findings to Architecture Areas and Acceptance Tests

**Reference convention:** The Charter section references below identify sections in Project Charter v0.1. Exact section numbering for v0.1/v0.2 technical architecture documents could not be independently checked because their complete files were not retrievable in this review. The correction references identify the relevant technical design area, not a claim that the source document contains a finalized section.

| Finding | Severity | Architecture area | Required correction | Required acceptance test |
|---|---|---|---|---|
| CRIT-01 | Critical | Events, health, approvals, evidence, reports, external operations | Separate immutable history from mutable projections | Historical state reconstruction for every lifecycle |
| CRIT-02 | Critical | Event ordering and reporting | Committed watermark and consistent project snapshot | Concurrent transaction/report consistency test |
| CRIT-03 | Critical | Approval and external execution | Define at-least-once delivery and ambiguity recovery | Crash after remote success test |
| CRIT-04 | Critical | Database schema and project isolation | Complete composite-FK inventory and deletion policy | Cross-project FK violation suite |
| CRIT-05 | Critical | POC plan | Split POC into independently verifiable stages | Stage-specific acceptance evidence |
| HIGH-01 | High | Worker lease protocol | Atomic fencing validation on every protected write | Stale worker token test |
| HIGH-02 | High | External dispatcher | Provider idempotency/reconciliation boundary | Expired dispatcher with in-flight request test |
| HIGH-03 | High | Approval lifecycle | Bind approval to immutable operation intent | Approval replay and crash-boundary tests |
| HIGH-04 | High | Agent contracts | Strict operation schemas plus runtime authorization | Schema, stale-version, and unauthorized-operation tests |
| HIGH-05 | High | Scheduling engine | Complete calendar and time-zone semantics | DST, holiday, lag, and calendar-boundary tests |
| HIGH-06 | High | Event schema evolution | Deterministic versioned upcasting | Replay old events under pinned versions |
| HIGH-07 | High | Evidence and reporting | Pin external synchronization watermarks | Stale GitHub evidence reporting test |
| DB-01 | High | Objectives/deliverables | Composite project FK | Cross-project objective reference rejected |
| DB-02 | High | Tasks/milestones | Typed task/milestone relationships | Cross-project milestone reference rejected |
| DB-03 | High | Dependencies | Two composite task FKs and self-edge check | Cross-project and self-dependency rejected |
| DB-04 | High | Evidence/claims | Composite evidence and claim-link FKs | Cross-project evidence link rejected |
| DB-05 | High | Health/baselines | Composite assessment/baseline FK | Cross-project baseline rejected |
| DB-06 | High | Reports and generic links | Typed link tables or entity registry | Invalid polymorphic reference rejected |
| DB-07 | High | Project deletion | Explicit archival and retention policy | Parent deletion cannot erase retained history |
| HIST-01 | High | Historical reconstruction | Separate valid time from committed knowledge time | Late-arriving fact test |
| HIST-02 | High | Historical reports | Consistent multi-aggregate watermark | Report snapshot consistency test |
| AGENT-01 | High | Proposal schemas | Operation-specific payload schemas | Unknown operation and invalid payload rejected |
| AGENT-02 | High | Authorization | Independent runtime policy check | Valid schema but unauthorized operation rejected |
| SCHED-01 | High | Scheduling | Define start/finish and lag semantics | All four dependency equation tests |
| SCHED-02 | High | Cyclic scheduling | Solver-based feasibility, not cycle rejection alone | Two feasible and two infeasible cycle tests |

---

# Final Answer

## Is the architecture genuinely ready for a restricted POC?

**Not in its current documented form.**

It contains fundamental design gaps that should be resolved before implementing the proposed full vertical slice.

The most important are:

1. Immutable historical records are not yet consistently separated from mutable operational projections.
2. Event ordering and project-wide historical snapshot consistency are not fully defined.
3. Local fencing and approval transactions do not guarantee exactly-once external execution.
4. Database-level project isolation has not been demonstrated by a complete schema constraint inventory.
5. The proposed POC is too broad to isolate and prove the critical guarantees.

A smaller POC is achievable after those corrections. It should begin with database-enforced project isolation, atomic aggregate/event persistence, immutable history, deterministic replay, and strict proposal validation.

Only after that foundation is demonstrated should scheduling, worker execution, approval handling, and external-operation recovery be added.

**The architecture is promising as a product direction, but it is not yet a sufficiently closed technical design to authorize the proposed POC without first resolving the critical defects above.**

---

## Review boundaries and confidence

- The Project Charter v0.1 was available for inspection.
- The complete text of the three named technical architecture artifacts was not available for line-by-line verification.
- Technical findings about the focused correction are based on its described mechanisms and the prior design details available in the conversation.
- No repository changes were made.
- No GitHub actions, files, branches, commits, issues, or pull requests were created or modified.
- No implementation or tests were executed.
- DEC-01 through DEC-05 remain unresolved and unchanged.
- No production-readiness approval is given.
