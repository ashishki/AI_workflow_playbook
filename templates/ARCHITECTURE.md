# Architecture — {{PROJECT_NAME}}

Version: 1.0
Last updated: {{DATE}}
Status: Draft

---

## System Overview

{{PROJECT_NAME}} is {{ONE_PARAGRAPH_DESCRIPTION}}. It serves {{PRIMARY_USER_TYPES}} and is designed to {{PRIMARY_GOAL}}. The system {{KEY_ARCHITECTURAL_CHARACTERISTIC, e.g., "is stateless at the application layer with all persistent state in PostgreSQL and Redis"}}.

---

## Problem Fit and Adoption Reality

### Problem-First Entry Gate

| Question | Answer |
|----------|--------|
| Concrete operational pain | {{What currently breaks, stalls, costs too much, or depends on fragile human effort}} |
| Current workaround | {{How the team solves this today without the new system}} |
| Why existing process is insufficient | {{Why checklists, CI, ordinary review, scripts, or manual SOPs are not enough}} |
| First user / operator who feels the pain | {{Specific role or team}} |
| What would make v1 not worth adopting | {{Concrete adoption failure condition}} |
| First proof of value | {{Metric or observation that proves practical usefulness}} |

### Adoption Reality Gate

| Boundary | Decision |
|----------|----------|
| Work AI is expected to improve | {{Specific workflow or task, not a broad headcount claim}} |
| Work AI will not replace | {{Human judgment, approval, accountability, domain expertise, or relationship work that remains human-owned}} |
| Claims not allowed before evidence | {{Claims that must not be made until evals, tests, or production evidence support them}} |
| Demo-to-production evidence required | {{What must be measured before moving from impressive demo to trusted workflow}} |

If this section cannot name a real pain, current workaround, and first proof of
value, the project should be reduced to a discovery / measurement phase before
agentic implementation begins.

---

## Solution Shape

| Decision | Selection | Justification |
|----------|-----------|---------------|
| Primary shape | {{Deterministic subsystem \| Workflow orchestration \| Bounded ReAct/tool-using agent \| Higher-autonomy agent \| Hybrid}} | {{Why this is the minimum sufficient shape}} |
| Governance level | {{Lean \| Standard \| Strict}} | {{Why this control intensity is proportionate}} |
| Runtime tier | {{T0 \| T1 \| T2 \| T3}} | {{Why this tier is justified and lower tiers are insufficient}} |

### Rejected Lower-Complexity Options

| Rejected option | Why it is insufficient |
|-----------------|------------------------|
| Deterministic-only | {{Why not deterministic everywhere}} |
| Workflow or human-in-the-loop assistant | {{Why a simpler bounded flow is insufficient}} |
| Simple tool use without planning / loops | {{Why this simpler pattern is insufficient}} |

### Minimum Viable Control Surface

List the smallest set of controls that still matches system risk. Keep this short.

- {{CONTROL_1}}
- {{CONTROL_2}}

### Human Approval Boundaries

| Boundary | Human approval required? | Why |
|----------|--------------------------|-----|
| {{e.g., destructive external action}} | {{yes / no}} | {{rationale}} |
| {{e.g., production deployment}} | {{yes / no}} | {{rationale}} |

### Deterministic vs LLM-Owned Subproblems

| Subproblem | Owner | Reason |
|------------|-------|--------|
| Validation / permissions / policy checks | {{Deterministic \| LLM}} | {{Why}} |
| Transformations / calculations / thresholds | {{Deterministic \| LLM}} | {{Why}} |
| Retries / idempotency / audit triggers | {{Deterministic \| LLM}} | {{Why}} |
| {{OPTIONAL_SUBPROBLEM}} | {{Deterministic \| LLM}} | {{Why}} |

### Runtime and Isolation Model

For T0/T1 projects, keep this section concise. For T2/T3 projects, fill every row explicitly.

| Property | Decision |
|----------|----------|
| Isolation boundary | {{managed boundary \| container boundary \| ephemeral isolated runtime \| persistent privileged worker}} |
| Persistence model | {{stateless \| DB-backed \| persistent worker state \| snapshot-backed \| N/A}} |
| Network model | {{required egress, denied egress, service-to-service expectations \| N/A}} |
| Secrets model | {{where secrets live and what each runtime may access \| N/A}} |
| Runtime mutation boundary | {{whether shell/package/toolchain/service mutation is allowed and by whom}} |
| Rollback / recovery model | {{how runtime or state is restored after failure}} |

State explicitly why a lower runtime tier is insufficient if selecting T2 or T3.

#### T3 External Runtime Reference: Hermes Agent

<!--
Include this sub-section only when Runtime tier = T3, Solution shape =
Higher-autonomy agent, and Hermes is being evaluated or selected. Delete if T0,
T1, T2, or if the T3 runtime is not Hermes-based.
-->

When T3 is selected with a higher-autonomy agent shape, Hermes Agent
(NousResearch) may be evaluated as an external candidate runtime. It provides:

- Persistent server-resident execution with SQLite-backed session history
- Messaging gateway (Telegram, Slack, Discord, and 12+ other platforms) for push notifications and human-in-the-loop interactions
- Cron scheduling with file-lock isolation and configurable delivery targets
- Subagent delegation (depth-2, summary-passing, restricted child toolsets)
- Six execution backends: local, Docker, SSH, Modal, Daytona, Singularity

Before selecting Hermes or rebuilding any Hermes-shaped subsystem, run
`docs/hermes_agent_reference_policy.md §Hermes Open-Source Reuse Gate`.
Record whether the decision is `direct_runtime`, `runtime_adapter`,
`vendored_component`, `adapted_code`, `pattern_only`, or `reject`, with source
repo, release or commit SHA, and fit/security notes.

For non-Hermes runtime or workflow references, use
`reference/solution_references.md` and
`docs/dynamic_workflow_reference_policy.md`.

**Required configuration for playbook compatibility:**

| Rule | Setting | Rationale |
|------|---------|-----------|
| Cron job memory isolation | `skip_memory=True` on all scheduled jobs | Prevents cross-session state contamination |
| Community skills | Disabled or pinned to reviewed versions | Community registry is an unaudited third-party surface |
| Plugin system | In-house only; reviewed as application code | Plugins run in-process with no sandboxing |
| Docker network | `--network none` by default | Egress must be declared and justified in §Network model |
| Credential scope | Scoped per-workload via env allowlist | Subagents must not inherit parent's full credential set |
| Learning loop | Evaluated in `docs/agent_eval.md` before production activation | Autonomous skill creation without review gate is a P1 |

See `docs/IMPLEMENTATION_CONTRACT.md §Conditional Rules for T2 / T3 §Hermes Agent` for the full governance rules and P1/P2 violation thresholds.

---

## Inference / Model Strategy

Include this section only if the system uses LLM inference in production behavior. Omit it for fully deterministic systems.

| Path / Task | Model class | Why this class | Fallback / escalation | Budget / latency constraint |
|-------------|-------------|----------------|-----------------------|-----------------------------|
| {{e.g., routing / classification}} | {{small / fast / reasoning / multimodal / long-context}} | {{Why this is the minimum sufficient choice}} | {{fallback or stronger-model trigger}} | {{e.g., "< $X / 1k calls", "p95 < 800ms"}} |
| {{e.g., extraction / generation / planning}} | {{...}} | {{...}} | {{...}} | {{...}} |

Rules:
- choose models per workload, not one global default unless justified
- record deterministic alternatives considered
- justify stronger models by quality, latency, context, or capability needs
- keep price-source notes in project docs or NFR history with date if cost is an explicit constraint

---

## Cost Budget and Attribution

Include this section when the system uses LLM inference, agents, dynamic
workflows, retrieval, eval generation, or multi-agent review.

| Budget Scope | Limit | Approval Trigger | Attribution Fields | Evidence Location |
|--------------|-------|------------------|--------------------|-------------------|
| Per run/task | {{e.g., $X/run or max tokens/calls}} | {{who approves overrun}} | {{project, task/workflow, agent/role, model, user/operator, feature, environment}} | {{docs/COST_BUDGET.md or inline}} |
| Monthly | {{e.g., $X/month}} | {{threshold}} | {{...}} | {{...}} |

Rules:
- Standard/Strict projects with recurring or materially costly AI usage keep a
  dedicated `docs/COST_BUDGET.md`
- model escalation, retry expansion, tool-call expansion, fan-out, or dynamic
  workflow changes require a matching budget update or approval
- cost reductions must preserve quality/eval and latency thresholds

## AI Cost Architecture

Include this section when AI spend is recurring/material, prompt caching or
batch lanes are used, or routing/cascades affect cost and quality. Use
`docs/ai_cost_architecture.md` for the full artifact when the table below is
not enough.

| Area | Decision | Evidence |
|------|----------|----------|
| Workload classes | {{e.g., architecture_review, implementation_fix, summarization_packet}} | {{docs/ai_cost_architecture.md or inline}} |
| Model tiers | {{Allowed model class per workload; escalation rule}} | {{COST_BUDGET / eval / ADR}} |
| Output and effort caps | {{max output tokens, reasoning/effort limits where available}} | {{budget or task policy}} |
| Prompt cache layout | {{stable prefix, cache breakpoint, volatile suffix, or N/A}} | {{docs/cache_context_layout.md / telemetry}} |
| Batch / async lane | {{evals, enrichment, reports, nightly checks, or N/A}} | {{workflow docs}} |
| Routing maturity | {{L0-L6 from provider routing policy}} | {{docs/provider_routing_policy.md}} |
| Dynamic router | {{not used / planned / active}} | {{docs/router_eval.md when active}} |
| Cascade policy | {{not used / calibrated verifier / independent judge}} | {{docs/router_eval.md when active}} |

Rules:
- Routing is a policy execution detail inside architecture boundaries. It may
  choose only among approved model tiers, budget limits, data boundaries, and
  escalation rules.
- Dynamic routing and cascades require `docs/router_eval.md` before production
  use.
- A cheap model must not self-certify high-risk outputs without calibration
  evidence.
- Prompt caching must keep stable context above the cache boundary and volatile
  task state below it.

---

## Capability Profiles

<!--
REQUIRED: Declare which capability profiles are active. This is a Phase 1 architectural decision.
Each profile defaults to OFF. Decide once in Phase 1; changing status requires an ADR.
Capability profiles are separate from the primary solution shape and runtime tier above.
See PLAYBOOK.md §2c for decision criteria and the 9-property profile invariant.
-->

| Profile    | Status        | Evaluation Artifact         | Justification |
|------------|---------------|-----------------------------|---------------|
| RAG        | {{ON \| OFF}} | `docs/retrieval_eval.md`   | {{one paragraph — why retrieval is or is not needed}} |
| Tool-Use   | {{ON \| OFF}} | `docs/tool_eval.md`        | {{one paragraph — why LLM-directed tool calls are or are not needed}} |
| Agentic    | {{ON \| OFF}} | `docs/agent_eval.md`       | {{one paragraph — why a multi-step decision loop is or is not needed}} |
| Planning   | {{ON \| OFF}} | `docs/plan_eval.md`        | {{one paragraph — why structured plan output is or is not needed}} |
| Compliance | {{ON \| OFF}} | `docs/compliance_eval.md` | {{one paragraph — whether a named regulatory framework applies (HIPAA, SOC 2, PCI-DSS, GDPR) and whether compliance evidence collection is a launch gate}} |

<!--
For each profile with Status = ON, fill in its sub-sections below.
For each profile with Status = OFF, delete its sub-sections.

Compatibility notes:
- Agentic ⊄ Tool-Use: an agentic system may call tools, but Tool-Use profile governs the
  tool-specific design contracts (side effects, idempotency, unsafe-action gates). If the
  system has both an agent loop and LLM-directed tool calls, both profiles must be ON.
- Retrieval semantics are owned by RAG: if an agentic system performs retrieval, RAG profile
  (not Agentic) governs ingestion, indexing, corpus isolation, and insufficient_evidence.
- The Orchestrator dispatches deep review on task type tags — keep tags in tasks.md accurate:
  rag:data-readiness, rag:ingestion, rag:query, rag:eval, rag:routing, rag:harness, rag:graph, rag:attribution, tool:schema, tool:unsafe, agent:loop, agent:handoff, plan:schema,
  compliance:control, compliance:audit, compliance:evidence.
-->

## Harness Boundary

<!--
Include this section when Tool-Use or Agentic is ON, or when the system compares
models/prompts/tools for the same workflow. Delete for fully deterministic
systems with no LLM-directed tool calls or loops.

The harness is the evaluated unit: model + prompt + tools + memory/state +
retries + recovery + permissions + traces + human handoff + eval. Use
templates/AGENT_HARNESS_DESIGN.md for the full card when this table is not
enough.
-->

| Harness area | Decision | Evidence / artifact |
|--------------|----------|---------------------|
| Model boundary | {{model class, fallback, escalation rule}} | {{eval/cost reference}} |
| Prompt boundary | {{system policy, task prompt, output schema, cache boundary}} | {{prompt/schema reference}} |
| Tool registry | {{LLM-callable tools, side effects, idempotency}} | {{Tool Catalog / tool eval}} |
| Memory/state | {{what persists, schema, owner, retention, reset rule}} | {{state schema / ADR}} |
| Retry policy | {{retryable errors, caps, idempotency requirement}} | {{recovery tests}} |
| Recovery policy | {{fallback, partial result, dead-letter, human handoff}} | {{ERROR_RECOVERY_PLAYBOOK / eval cases}} |
| Permission policy | {{allowed, ask, sandbox, escalate, blocked}} | {{AGENTS.md / tool policy}} |
| Trace schema | {{required events and artifacts}} | {{AGENT_TRACE_SCHEMA / logs}} |
| Human handoff | {{when the agent must ask, stop, or request approval}} | {{HITL policy}} |
| Termination | {{max iterations, timeout, stop conditions}} | {{agent eval}} |

Rule: do not compare model A vs model B without recording the harness version.
Rule: no silent workaround when data, permission, credentials, approval, or
evidence is missing.

### Profile: RAG

<!--
Include this sub-section only when RAG Status = ON in the Capability Profiles table above.
If RAG Status = OFF, delete from here through the end of this profile.
-->

#### RAG Architecture

| RAG evaluation field | Decision |
|----------------------|----------|
| RAG shape | {{fixed_pipeline \| agentic_search \| routed \| graph \| hybrid}} |
| Lexical baseline | {{grep \| BM25 \| sparse equivalent \| justified exception}} |
| Production retriever | {{lexical \| dense \| hybrid \| routed \| graph + version}} |
| Routing/topology status | {{off \| conditional \| active with taxonomy/version/fallback}} |
| Harness/delivery profile | {{fixed pipeline inline \| custom/provider harness + inline/file/progressive_disclosure}} |
| Corpus/dataset/config identity | {{manifest/cases/corpus refs and hashes}} |
| Machine eval manifest | `.playbook/rag_eval_manifest.json` / n/a |
| No-answer policy | {{insufficient_evidence trigger and owner}} |
| Eval tiers | {{diagnostic \| release-gated \| empirical with holdout}} |
| Optional graph attribution | {{off \| perturbation with human/independent oracle and cost budget}} |
| Rollback/re-index path | {{how index/model/router/prompt change is reverted}} |
| Online monitoring | {{no-answer, fallback, latency, index age, corrections, drift triggers}} |

**Ingestion pipeline** (offline / scheduled):
```
extract → normalize → chunk → embed → index
```

| Stage | Description | Technology |
|-------|-------------|------------|
| Extract | {{Where documents come from and how they're fetched}} | {{e.g., S3 sync, API poll, webhook}} |
| Normalize | {{Format normalization — PDF to text, markdown cleaning, etc.}} | {{e.g., pdfplumber, markdownify}} |
| Chunk | {{Chunking strategy — fixed size, semantic, by section}} | {{e.g., LangChain text splitter, custom}} |
| Embed | {{Embedding model and rationale}} | {{e.g., OpenAI text-embedding-3-small}} |
| Index | {{Vector store and index schema version}} | {{e.g., pgvector, Qdrant, Pinecone}} |

**Query-time pipeline** (online / per-request):
```
query analyze → retrieve → rerank/filter → assemble evidence → answer | insufficient_evidence
```

| Stage | Description | Technology |
|-------|-------------|------------|
| Query analyze | {{Query reformulation, intent detection, or HyDE if applicable}} | {{e.g., LLM rewrite, none}} |
| Retrieve | {{Similarity search — top-K, threshold, hybrid if applicable}} | {{e.g., pgvector cosine, BM25 hybrid}} |
| Rerank/filter | {{Reranking model or filter rules}} | {{e.g., cross-encoder, none}} |
| Assemble evidence | {{How retrieved chunks are formatted into context}} | {{e.g., XML-tagged blocks, numbered references}} |
| Answer / insufficient_evidence | {{Decision rule for when to answer vs. return insufficient_evidence}} | {{e.g., confidence threshold, minimum chunk count}} |

The `insufficient_evidence` path is **not optional**. When retrieved evidence does not support an answer, the system must return `insufficient_evidence` rather than fabricating a response.

For agentic RAG, the evaluated unit is retriever + harness + delivery profile +
context-consumption loop. Record files/artifacts opened and read, returned
results actually consumed, retries, termination reason, tokens, latency, cost,
and unsuccessful read/integration paths.

#### Corpus Description

| Property | Value |
|----------|-------|
| Source documents | {{What documents are indexed}} |
| Update frequency | {{How often the corpus changes}} |
| Estimated size | {{Number of documents / chunks / tokens at index time}} |
| Access control | {{Who/what can query which corpus segments}} |

#### Data Readiness Gate

Before embeddings or retrieval eval, complete `templates/RAG_DATA_READINESS.md`
or an equivalent project section.

| Readiness area | Decision / evidence |
|----------------|---------------------|
| Source inventory and owners | {{sources, owners, approval}} |
| Parser coverage by format | {{parse success report}} |
| Empty/duplicate/stale docs | {{counts and handling rule}} |
| Required metadata | {{source_id, date, ACL, version, language, type}} |
| Access-control metadata | {{ACL source and enforcement plan}} |
| PII/regulated data | {{classification, redaction, retention}} |
| Gold evidence seed | {{query-to-document/span examples}} |
| Corpus snapshot identity | {{snapshot ref and SHA-256}} |

Do not treat retrieval metrics as valid if data readiness is unknown.

#### Retrieval / Embedding Strategy

| Decision | Selection | Why |
|----------|-----------|-----|
| Retrieval mode | {{lexical \| dense \| hybrid \| routed \| graph}} | {{Why this is the minimum sufficient retrieval mode}} |
| Modalities in scope | {{e.g., text only \| text + images \| text + PDFs}} | {{Which modalities are truly required now}} |
| Lexical baseline considered? | {{yes \| no}} | {{If no, justify; dense retrieval must not be accepted without a comparable lexical baseline}} |
| Embedding provider / model | {{provider-neutral description + concrete model/version in project docs}} | {{Why this option fits quality, cost, and latency constraints}} |
| Stability status | {{stable \| preview \| experimental}} | {{Risk posture for this choice}} |
| Fallback / migration path | {{text-only fallback, prior model, or re-index plan}} | {{How retrieval continues if the model changes or is withdrawn}} |

Bias toward `text-only` unless multimodal retrieval is clearly justified by product behavior. If `multimodal` is selected, explain why extracting text or metadata alone is insufficient.

Do not enable routed/domain topology unless real maintained domain boundaries,
ACL/owner boundaries, costly route errors, or persistent cross-domain
distractors justify the taxonomy. Do not enable graph perturbation unless the
system has structured evidence and an independent oracle for high-risk
attribution claims.

#### Index Strategy

- **Embedding model:** {{Model name and version}} — rationale: {{why this model}}
- **Chunking:** {{Strategy and chunk size}} — rationale: {{why this chunking approach}}
- **Vector dimensions / representation contract:** {{dimension count or provider-managed opaque representation}} — rationale: {{why this is stable enough for the index design}}
- **Index schema version:** v1 — changes require ADR; re-indexing required on schema change
- **Max index age:** {{e.g., "24 hours"}} — staleness beyond this threshold must trigger an alert
- **Evaluation plan:** {{text-only baseline, modality-specific query set, fallback checks}} — rationale: {{how retrieval quality will be validated}}

#### Risks (RAG-specific)

| Risk | Mitigation |
|------|------------|
| Hallucination on weak evidence | Confidence threshold at retrieval; `insufficient_evidence` path required |
| Schema drift (embedding model / chunk format change) | Version index schema; ADR required before model change; full re-index on change |
| Stale index | Max age policy ({{MAX_AGE}}); staleness check on health endpoint |
| Corpus isolation failure | {{Corpus-level ACL strategy — e.g., namespace per tenant, filter at retrieval layer}} |
| Retrieval latency regression | Latency acceptance criteria per RAG task; tracked in baseline |
| Multimodal cost or complexity overrun | {{Keep text-only as baseline; enable only the modalities that materially improve retrieval outcomes}} |
| Preview model instability | {{Document stable vs. preview status; define fallback model and re-index / migration path}} |

### Profile: Tool-Use

<!--
Include this sub-section only when Tool-Use Status = ON. Delete if OFF.
-->

#### Tool Catalog

| Tool | Function signature | Side effects | Idempotency | Permission required | Retry policy |
|------|--------------------|-------------|-------------|---------------------|--------------|
| {{TOOL_1}} | `{{signature}}` | {{read / write / destructive}} | {{yes / no}} | {{permission}} | {{strategy}} |

#### Unsafe-Action Policy

_Destructive or irreversible tool calls (delete, send, charge, publish):_

| Tool | Why unsafe | Confirmation mechanism | Rollback path |
|------|-----------|----------------------|---------------|
| {{TOOL_N}} | {{reason}} | {{confirmation step}} | {{rollback or "none — irreversible, require explicit approval"}} |

#### Risks (Tool-Use-specific)

| Risk | Mitigation |
|------|------------|
| Side effect on partial failure | Idempotency keys; retry only idempotent calls |
| Unsafe action without confirmation | Mandatory confirmation step before destructive calls |
| Tool schema drift | Schema versioning; generation-time validation test per schema version |
| Permission escalation via tool chaining | Permission check at each tool boundary, not only at the entry point |

---

### Profile: Agentic

<!--
Include this sub-section only when Agentic Status = ON. Delete if OFF.
-->

#### Agent Roles

| Role | Authority scope | Inputs | Outputs | Termination conditions |
|------|----------------|--------|---------|----------------------|
| {{ROLE_1}} | {{what it may decide and act on}} | {{inputs}} | {{outputs}} | {{how it terminates}} |

#### Loop Termination Contract

- **Maximum iterations:** {{N}}
- **Normal termination:** {{condition — e.g., goal achieved, all tasks complete}}
- **Forced termination:** {{trigger — e.g., timeout, max steps reached, human interrupt}}
- **Non-termination behavior:** {{fallback or error — e.g., return partial result, raise alert}}

#### Agent Handoff Protocol

_How state transfers between agent roles or across loop iterations:_

{{Describe the mechanism — shared state file, message payload, direct structured return, etc.
Specify what the receiving role must validate before proceeding.}}

#### Risks (Agentic-specific)

| Risk | Mitigation |
|------|------------|
| Infinite loop | Hard iteration cap in termination contract; enforced, not advisory |
| Authority boundary violation | Permission check at each role boundary; not delegatable |
| State corruption across iterations | Explicit state schema; validated before each iteration |
| Handoff failure | Handoff integrity test required per agentic task |

---

### Profile: Planning

<!--
Include this sub-section only when Planning Status = ON. Delete if OFF.
-->

#### Plan Schema

_A valid plan produced by this system has the following structure:_

```json
{
  "schema_version": "{{VERSION}}",
  "goal": "string",
  "steps": [
    {
      "id": "string",
      "action": "string",
      "depends_on": ["step_id"],
      "approval_required": false,
      "{{ADDITIONAL_FIELDS}}": "..."
    }
  ]
}
```

Schema version is immutable once published. Changes require an ADR.

#### Plan Validation

- **Validation mechanism:** {{how plans are validated at generation time — e.g., JSON Schema, Pydantic model}}
- **Invalid plan behavior:** {{reject with error / request replan / escalate to human}}
- **Replan trigger conditions:** {{when replanning is allowed — e.g., context hash mismatch, step failure}}

#### Plan-to-Execution Contract

_How a generated plan is consumed downstream:_

{{Describe the interface — API endpoint, file handoff, human review gate, execution engine. Specify
what the consumer must validate before executing any step.}}

#### Risks (Planning-specific)

| Risk | Mitigation |
|------|------------|
| Invalid plan accepted without validation | Schema validation gate before plan leaves the system |
| Stale plan on changed context | Context hash in plan; replan trigger on mismatch |
| Unapproved high-risk step executed | Approval gates declared in schema; enforced at execution |
| Plan schema drift between producer and consumer | Schema versioning; consumers reject unknown versions |

### Profile: Compliance

<!--
Include this sub-section only when Compliance Status = ON in the Capability Profiles table above.
If Compliance Status = OFF, delete from here through the end of this profile.
-->

#### Applicable Frameworks

| Framework | Applicable controls scope | Evidence owner | Attestation deadline |
|-----------|--------------------------|----------------|---------------------|
| {{FRAMEWORK_1}} | {{e.g., "SOC 2 Type II — CC6, CC7, CC8"}} | {{e.g., "Security team"}} | {{DATE or "ongoing / annual"}} |

#### Data Classification

| Field | Classification | Storage control | Transmission control | Retention |
|-------|---------------|-----------------|---------------------|-----------|
| {{FIELD_1}} | {{PHI / PII / PAN / Internal}} | {{e.g., "encrypted at rest (AES-256)"}} | {{e.g., "TLS 1.2+ only; never external"}} | {{e.g., "6 years (HIPAA)"}} |

<!--
At minimum: list every field that is regulated by the declared framework(s).
PHI: Protected Health Information (HIPAA)
PII: Personally Identifiable Information (GDPR, CCPA)
PAN: Primary Account Number / payment card data (PCI-DSS)
-->

#### Audit Log Requirements

- **Required events:** {{list — e.g., "authentication (success/failure), authorization decision, data read (PHI fields), data write, data deletion, admin actions"}}
- **Retention period:** {{e.g., "6 years (HIPAA minimum)"}}
- **Tamper-evidence mechanism:** {{e.g., "append-only PostgreSQL table with DELETE privilege revoked; verified by COMP-3 review check"}}
- **Log format:** `{timestamp, actor_id, action, resource_type, resource_id, result, trace_id}`

#### Risks (Compliance-specific)

| Risk | Mitigation |
|------|------------|
| Regulated field leaked in logs or spans | Data classification table; PII-scrubbing in log formatter; COMP-1 review check at every phase boundary |
| Audit log gap on partial transaction failure | Transactional audit write (same DB transaction as the event) or saga with compensating log entry |
| Evidence not collected before attestation deadline | `docs/compliance_eval.md` lifecycle tied to compliance-tagged task completion gate; COMP-4 check |
| Control implementation drifting from documentation | COMP-4 enforces artifact currency; COMP-5 enforces code-level enforcement of documented policies |
| Retention policy never enforced | Retention boundary test required for each regulated field; COMP-5 check |

---

## Component Table

| Component | File / Directory | Responsibility |
|-----------|-----------------|----------------|
| {{COMPONENT_1}} | `{{PATH_1}}` | {{RESPONSIBILITY_1}} |
| {{COMPONENT_2}} | `{{PATH_2}}` | {{RESPONSIBILITY_2}} |
| {{COMPONENT_3}} | `{{PATH_3}}` | {{RESPONSIBILITY_3}} |
| {{COMPONENT_4}} | `{{PATH_4}}` | {{RESPONSIBILITY_4}} |

<!--
Add a row for every significant component: API layer, service layer, data access layer,
background workers, middleware, shared utilities (tracing, auth), database models/schemas.
-->

---

## Data Flow — Primary Request Path

The following steps describe the end-to-end path for a {{PRIMARY_REQUEST_TYPE, e.g., "standard authenticated API request"}}:

1. Client sends `{{HTTP_METHOD}} {{PATH}}` with {{AUTH_MECHANISM, e.g., "Bearer token in Authorization header"}}.
2. {{MIDDLEWARE_OR_GATEWAY}} validates {{WHAT_IS_VALIDATED}}.
3. {{AUTH_COMPONENT}} verifies {{AUTH_VERIFICATION_DETAIL}}.
4. Request reaches `{{HANDLER_FILE}}`. The handler extracts validated params and delegates to `{{SERVICE}}`.
5. `{{SERVICE}}` {{WHAT_SERVICE_DOES}}.
6. {{DATA_ACCESS_DETAIL, e.g., "SQLAlchemy executes a parameterized query against PostgreSQL"}}.
7. Response is constructed and returned as `{{RESPONSE_SHAPE}}`.

<!--
Write one flow for the primary use case (happy path).
Add additional flows below for background jobs, webhooks, or other significant paths.
-->

---

## Tech Stack

| Component | Choice | Rationale |
|-----------|--------|-----------|
| Language | Python {{PYTHON_VERSION}} | {{RATIONALE}} |
| Framework | {{FRAMEWORK, e.g., FastAPI}} | {{RATIONALE}} |
| Database | {{DATABASE, e.g., PostgreSQL 16}} | {{RATIONALE}} |
| ORM / query layer | {{ORM, e.g., SQLAlchemy 2.x}} | {{RATIONALE}} |
| Cache | {{CACHE, e.g., Redis 7}} | {{RATIONALE}} |
| Task queue | {{TASK_QUEUE, e.g., "none in v1"}} | {{RATIONALE}} |
| Observability | {{TRACING, e.g., OpenTelemetry}} | {{RATIONALE}} |
| Lint / format | ruff | Unified linter and formatter; zero configuration drift |
| Test framework | pytest | Industry standard; rich fixture system |
| CI | GitHub Actions | {{RATIONALE}} |
| Deployment | {{DEPLOYMENT_TARGET}} | {{RATIONALE}} |

---

## Security Boundaries

### Authentication

{{DESCRIBE_AUTH_MECHANISM}}

Example: "All API endpoints except `/health` and `/auth/token` require a valid JWT Bearer token. Tokens are issued by `POST /auth/token` and expire after {{EXPIRY_DURATION}}. Revoked tokens are stored in Redis with TTL matching the remaining token lifetime."

### Tenant Isolation

{{IF_MULTI_TENANT: Describe how tenant isolation is enforced at each layer}}
{{IF_SINGLE_TENANT: "This is a single-tenant system. Tenant isolation is not applicable."}}

Example for RLS: "PostgreSQL Row-Level Security is enabled on all tenant-scoped tables. Every database session sets `SET LOCAL app.tenant_id = :tid` before executing any query. RLS policies enforce that `app.tenant_id` matches the `tenant_id` column on every SELECT, INSERT, UPDATE, and DELETE."

### PII Policy

No PII is stored in logs, span attributes, or metrics. The following fields are considered PII in this system: {{LIST_PII_FIELDS, e.g., "email address, full name, phone number"}}. Where these must be referenced in observability, SHA-256 hashes are used.

PII is stored in the database in the following fields: {{LIST_PII_DB_FIELDS}}. Database access to these fields is {{ACCESS_POLICY, e.g., "unrestricted within the application tier; not exposed in logs or API responses beyond what the authenticated user owns"}}.

---

## Observability

<!--
Required section. Fill in before Phase 2.
If a tool is not yet decided, write "TBD — decide by Phase 2" in the relevant field.
Profile-specific metric requirements are defined in IMPLEMENTATION_CONTRACT.md §Observability.
-->

| Dimension | Choice | Notes |
|-----------|--------|-------|
| Tracing | {{e.g., OpenTelemetry + Jaeger \| custom noop tracer}} | Shared module: `{{TRACING_MODULE_PATH}}` |
| Metrics | {{e.g., Prometheus / statsd / CloudWatch}} | Required labels: `service`, `env`, `operation` |
| Logging | {{e.g., structlog JSON \| stdlib JSON formatter}} | Required fields: `trace_id`, `span_id`, `env`, `service` |
| Dashboards | {{link or N/A}} | |
| Alerting | {{P95 latency threshold + error rate threshold, or N/A}} | |

### Observability Invariants

- No PII in spans, metrics labels, or log messages (enforced by §PII Policy above).
- Health endpoint: `GET /health` — see §OBS-3 in `docs/IMPLEMENTATION_CONTRACT.md`.
- All external calls instrumented: spans required for DB, Redis, HTTP, LLM inference.

---

## External Integrations

| Integration | Purpose | Auth method | Rate limit / SLA |
|-------------|---------|-------------|-----------------|
| {{SERVICE_1}} | {{PURPOSE_1}} | {{AUTH_1}} | {{RATE_LIMIT_1}} |
| {{SERVICE_2}} | {{PURPOSE_2}} | {{AUTH_2}} | {{RATE_LIMIT_2}} |

<!--
If there are no external integrations, write: "None in v1."
-->

---

## External Agent Skills

Include this section when the project installs, enables, updates, vendors,
globally exposes, or depends on third-party/cross-project agent skills. If no
external skills are used, write `None in v1`.

| Skill | Source / version | Install scope | Capabilities | Trust record | Status |
|-------|------------------|---------------|--------------|--------------|--------|
| {{SKILL_NAME}} | {{URL + tag/commit/hash/signature}} | project-local / global | shell/network/file/env/MCP/tool/persistence/none | `docs/security/skills/{{skill}}/TRUST_RECORD.md` | approved / planned / rejected |

Rules:
- External skills are untrusted until the trust record is approved.
- Global install requires explicit human approval.
- Executable, networked, MCP/tool-enabled, file/env-accessing, persistent, or
  third-party skills require scan evidence and source pin/signature/hash.
- If a skill adds tools, update §Tool Catalog and Tool-Use profile artifacts.
- If a skill changes runtime tier, cost, compliance, or agentic behavior, update
  the corresponding architecture section and tasks before implementation.

---

## File Layout

```
{{PROJECT_NAME}}/
├── {{APP_DIR}}/               # Application source
│   ├── __init__.py
│   ├── {{ENTRY_POINT}}.py     # Application entry point / factory
│   ├── {{ROUTER_DIR}}/        # Route handlers (thin — delegate to services)
│   │   └── {{ROUTER_FILE}}.py
│   ├── {{SERVICE_DIR}}/       # Business logic (no HTTP dependencies)
│   │   └── {{SERVICE_FILE}}.py
│   ├── {{MODEL_DIR}}/         # Database models / schemas
│   │   └── {{MODEL_FILE}}.py
│   ├── middleware/             # Request middleware
│   │   └── auth.py
│   └── {{SHARED_UTILS}}/      # Shared utilities (tracing, config, etc.)
│       ├── tracing.py
│       └── config.py
├── tests/
│   ├── conftest.py            # Shared fixtures
│   ├── unit/                  # Unit tests (no I/O)
│   └── integration/           # Integration tests (with DB, cache)
├── {{MIGRATION_DIR}}/         # Database migrations
├── docs/
│   ├── ARCHITECTURE.md        # This file
│   ├── spec.md
│   ├── tasks.md
│   ├── CODEX_PROMPT.md
│   ├── IMPLEMENTATION_CONTRACT.md
│   ├── dev-standards.md
│   ├── audit/                 # Review cycle reports (append-only)
│   └── adr/                   # Architectural Decision Records (append-only)
├── .github/
│   └── workflows/
│       └── ci.yml
├── requirements.txt
├── requirements-dev.txt
├── pyproject.toml
└── README.md
```

## Feature Design Boundary

Architecture records durable system decisions and constraints. For medium- or
high-risk implementation work, put file tree diff, key signatures, control flow,
failure paths, maintainability risks, and vertical slices in
`docs/design/<feature-id>.md` with companion registry
`docs/design/<feature-id>.design.json`. Do not duplicate the full Feature Design
inside this architecture document.

---

## Runtime Contract

These environment variables are required at startup. The application must fail fast with a clear error message if any required variable is absent or malformed.

This section is only for environment variables. Runtime tier, isolation, persistence, network, secrets, and recovery decisions belong in `## Runtime and Isolation Model`.

| Variable | Description | Example value | Required |
|----------|-------------|---------------|----------|
| `{{ENV_VAR_1}}` | {{DESCRIPTION_1}} | `{{EXAMPLE_1}}` | Yes |
| `{{ENV_VAR_2}}` | {{DESCRIPTION_2}} | `{{EXAMPLE_2}}` | Yes |
| `{{ENV_VAR_3}}` | {{DESCRIPTION_3}} | `{{EXAMPLE_3}}` | No (default: `{{DEFAULT}}`) |

<!--
Never put credentials in this table. The "Example value" column shows the FORMAT of the value,
not a real value. Actual values live in environment variables or a secrets manager.
-->

---

## Continuity and Retrieval Model

Define how this project preserves and retrieves prior context without replacing canonical files.

### Canonical Truth

| Artifact | Authority |
|----------|-----------|
| `docs/ARCHITECTURE.md` | architecture and boundary decisions |
| `docs/IMPLEMENTATION_CONTRACT.md` | immutable implementation rules |
| `docs/tasks.md` | execution contract and task graph |
| `docs/CODEX_PROMPT.md` | live session state and open findings |
| `docs/adr/` | formal decision changes |
| `docs/audit/` + eval artifacts | review and proof history |

### Retrieval Convenience

| Artifact | Purpose | Required? |
|----------|---------|-----------|
| Nearest `README.md` | Link to the sources for a substantial boundary. One index may cover several folders. | `docs/README.md` for Standard/Strict, plus any required local entry points |
| `docs/COGNITION_MANIFEST.md` | repo-local map of canonical memory, retrieval scopes, generated artifact policy, and Obsidian optionality | Required in Strict when cognition/vault/context packets are used; optional otherwise |
| `docs/DECISION_LOG.md` | quick recall of why key decisions were made | Standard/Strict required; Lean optional |
| `docs/IMPLEMENTATION_JOURNAL.md` | cross-session implementation handoff | Standard/Strict required; Lean optional |
| `docs/EVIDENCE_INDEX.md` | proof lookup across reviews / evals / heavy tasks | {{Yes \| No}} |

### Scoped Retrieval Rules

- Tasks that touch architecture, runtime, auth, retrieval semantics, compliance, migrations, or open findings must include `Context-Refs` in `docs/tasks.md`.
- Agents read task `Context-Refs` first, then only the linked canonical documents.
- Retrieval artifacts summarize and index. They do not overrule canonical files.
- At phase gates, check navigation for changed boundaries. Fix links in the
  nearest index or explain why it still suffices in the phase summary.
- Generated retrieval manifests and context packets are convenience artifacts. They must cite canonical paths before agents rely on them.
- If this project omits `docs/EVIDENCE_INDEX.md`, explain why the current evidence volume does not justify it.

---

## Cognition Layer

| Boundary | Rule |
|----------|------|
| Source of truth | Repo artifacts remain authoritative. |
| Obsidian | Optional markdown UI and graph browser only; not a backend or runtime dependency. |
| Generated index | `generated/cognition/index.json` may be produced by tooling and can be rebuilt from repo files. |
| Context packets | Role-scoped packets may be generated for major tasks, reviews, regressions, and architecture changes. |
| Semantic retrieval | Optional supplement only; deterministic links and citations decide what agents may rely on. |

Do not create daily notes, generic personal memory, autonomous memory agents, or vector-only memory systems for this project.

---

## Non-Goals (v1)

The following are explicitly out of scope for v1. They may be addressed in future versions.

- {{NON_GOAL_1}}
- {{NON_GOAL_2}}
- {{NON_GOAL_3}}
- {{ANTI_OVERENGINEERING_NON_GOAL, e.g., "No RAG in v1", "No autonomous planning loop", "No T2/T3 isolated runtime without ADR"}}

<!--
Non-goals are as important as goals. They prevent scope creep and give the review agents
a clear signal when a Codex implementation is going out of scope.

Good non-goals are specific: not "we won't build X" but "we won't support Y because Z —
it will be addressed in v2 when we have ADR-004 approved."
-->
