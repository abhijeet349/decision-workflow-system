# Architecture Document

## System Overview

The Decision Workflow System is a **configurable, multi-stage workflow orchestration platform** built for processing structured requests through rule-driven decision pipelines.

It separates **what** the workflow does (YAML configuration) from **how** it executes (Python engine), enabling business teams to modify rules and workflows without engineering changes.

---

## Architecture Diagram

```mermaid
graph TD
    subgraph "Client Layer"
        C["HTTP Client"]
    end

    subgraph "API Layer"
        API["FastAPI Routes"]
        MW["Middleware<br/>(Request ID, CORS)"]
    end

    subgraph "Engine Layer"
        WE["Workflow Engine<br/>(Orchestrator)"]
        RE["Rule Engine<br/>(Evaluator)"]
        DE["Decision Engine<br/>(Explainability)"]
    end

    subgraph "Infrastructure Layer"
        SM["State Manager<br/>(Thread-safe Store)"]
        AL["Audit Logger<br/>(Immutable Trail)"]
        IM["Idempotency Manager<br/>(Duplicate Detection)"]
        RM["Retry Manager<br/>(Exponential Backoff)"]
    end

    subgraph "Service Layer"
        ES["External Service Sim<br/>(Fraud, Credit, etc.)"]
        NS["Notification Service"]
    end

    subgraph "Configuration Layer"
        WY["workflows.yaml"]
        RY["rules.yaml"]
        CL["Config Loader"]
    end

    C --> MW --> API
    API --> WE
    WE --> RE
    WE --> DE
    WE --> SM
    WE --> AL
    WE --> IM
    WE --> RM
    WE --> ES
    WE --> NS
    RE --> CL
    WE --> CL
    CL --> WY
    CL --> RY
```

---

## Component Design

### 1. API Layer (`app/api/`)

- **FastAPI** with automatic OpenAPI/Swagger documentation
- **Request ID middleware** for distributed tracing
- **Dependency injection** wiring all components together
- Translates HTTP ↔ domain models, delegates to engines

### 2. Workflow Engine (`app/engine/workflow_engine.py`)

The central orchestrator. For each workflow:

1. Checks idempotency (prevents duplicates)
2. Loads workflow configuration from YAML
3. Creates workflow instance in state manager
4. Executes steps sequentially, handling each step type
5. Coordinates with rule engine, external services, retry manager
6. Produces a final decision via the decision engine
7. Records all events in the audit trail

**Step Types:**

| Type | Behavior |
|---|---|
| `validate` | Checks required fields are present |
| `rule_check` | Evaluates business rules from `rules.yaml` |
| `external_call` | Calls simulated external service with retry |
| `decision` | Final rule evaluation and decision preparation |
| `notification` | Sends workflow result notification |
| `manual_review` | Routes to human review queue |

**Failure Handling per Step:**

| On Failure | Behavior |
|---|---|
| `fail` | Stop workflow, mark as FAILED |
| `skip` | Log warning, continue to next step |
| `manual_review` | Pause workflow, set AWAITING_REVIEW |

### 3. Rule Engine (`app/engine/rule_engine.py`)

- Loads rules from `rules.yaml` at startup
- Evaluates rules using 10 operators: `>=`, `<=`, `>`, `<`, `==`, `!=`, `in`, `not_in`, `contains`, `between`
- Supports **composite rules** (AND/OR logic combining multiple rules)
- Reports per-rule pass/fail with severity (`error`, `warning`, `info`)
- Only `error`-severity failures block workflow progression

### 4. Decision Engine (`app/engine/decision_engine.py`)

- Aggregates all step results and rule evaluations
- Produces an approve/reject decision with detailed reasons
- Builds `DecisionExplanation` with full step traces for transparency

### 5. State Manager (`app/state/state_manager.py`)

- In-memory store (easily swappable to Redis/PostgreSQL)
- **Thread-safe** operations with `threading.RLock`
- Enforces **valid state machine transitions**:

```mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Running
    Pending --> Cancelled
    Running --> Completed
    Running --> Failed
    Running --> Rejected
    Running --> AwaitingReview
    Failed --> Retrying
    Failed --> Cancelled
    Retrying --> Running
    Retrying --> Failed
    AwaitingReview --> Running
    AwaitingReview --> Completed
    AwaitingReview --> Rejected
    Completed --> [*]
    Rejected --> [*]
    Cancelled --> [*]
```

- Optional **JSON file persistence** for crash recovery

### 6. Audit Logger (`app/audit/audit_logger.py`)

- Records 20+ event types (workflow started, step completed, rule evaluated, etc.)
- Immutable, timestamped entries
- Queryable by workflow ID and event type

### 7. Idempotency Manager (`app/core/idempotency.py`)

- Tracks client-provided or auto-generated idempotency keys
- Returns cached result for duplicate requests
- Deterministic key generation from request content (SHA-256)

### 8. Retry Manager (`app/core/retry.py`)

- Exponential backoff: `delay × multiplier^attempt`
- Per-step configurable `max_retries` and `retry_backoff_seconds`
- Both sync and async execution support
- Raises `RetryExhaustedError` after max attempts

### 9. Configuration System (`app/workflows/loader.py`)

- Reads `workflows.yaml` and `rules.yaml` at startup
- Validates against Pydantic models
- **Hot-reload** via `POST /config/reload` — no restart needed
- Singleton pattern with `lru_cache` for performance

---

## Scalability Considerations

| Concern | Current | Production Path |
|---|---|---|
| State Storage | In-memory dict | Redis cluster or PostgreSQL |
| Concurrency | Thread locks | Async workers (Celery) |
| Config Storage | Local YAML files | Centralized config service (etcd, Consul) |
| Audit Storage | In-memory list | Append-only DB (TimescaleDB) or event stream (Kafka) |
| External Services | Simulated | HTTP client with circuit breaker |

---

## Tradeoffs

| Decision | Pros | Cons |
|---|---|---|
| In-memory state | Zero setup, fast, great for demos | Lost on restart (mitigated by JSON persistence) |
| Sequential steps | Simple, predictable, easy to debug | No parallel branches (future: DAG support) |
| YAML config | Human-readable, version-controllable | No schema evolution tooling (future: migrations) |
| Synchronous execution | Request-response simplicity | Blocks on slow external calls (future: async) |
| Simulated services | Easy testing, no external deps | Must swap for real integrations in production |

---

## Security Considerations (Future)

- API authentication (JWT / API keys)
- Role-based access control for workflow operations
- Audit log tamper protection (hash chains)
- Input sanitization and rate limiting
- Secret management for external service credentials
