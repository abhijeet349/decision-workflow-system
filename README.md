# 🏗️ Decision Workflow System

> A **Configurable Workflow Decision Platform** that evaluates business rules, executes multi-stage workflows, and produces explainable decisions — all driven by YAML configuration, with zero code changes required to add or modify rules.

[![Python 3.12+](https://img.shields.io/badge/python-3.12+-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-green.svg)](https://fastapi.tiangolo.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

---

## ✨ Features

| Feature | Description |
|---|---|
| **Configurable Workflows** | Define multi-step workflows entirely in YAML |
| **Rule Engine** | 10+ operators, composite rules, severity levels |
| **Decision Explainability** | Full trace: input → rules → decision reasoning |
| **Idempotency** | Duplicate request detection via idempotency keys |
| **Retry & Backoff** | Exponential backoff with per-step retry config |
| **Audit Trail** | Immutable, timestamped log of every event |
| **External Service Sim** | Pluggable service simulator with failure injection |
| **State Management** | Thread-safe state with valid transition enforcement |
| **REST API** | 9 endpoints with OpenAPI/Swagger docs |
| **Docker Ready** | Dockerfile + docker-compose for one-command deploy |

---

## 🏛️ Architecture

```mermaid
graph TD
    Client["🖥️ Client / API Consumer"]
    API["🌐 FastAPI REST API"]
    WE["⚙️ Workflow Engine"]
    RE["📏 Rule Engine"]
    SM["💾 State Manager"]
    AL["📋 Audit Logger"]
    ES["🌍 External Services"]
    DE["🧠 Decision Engine"]
    NS["📧 Notification Service"]
    CFG["📄 YAML Config"]
    IM["🔑 Idempotency Manager"]
    RM["🔄 Retry Manager"]

    Client -->|HTTP Request| API
    API -->|Start/Retry/Query| WE
    WE -->|Evaluate Rules| RE
    WE -->|Read/Write State| SM
    WE -->|Record Events| AL
    WE -->|Call Services| ES
    WE -->|Produce Decision| DE
    WE -->|Send Alerts| NS
    WE -->|Check Duplicates| IM
    WE -->|Handle Failures| RM
    RE -->|Load Rules| CFG
    WE -->|Load Workflows| CFG

    style Client fill:#e1f5fe
    style API fill:#fff3e0
    style WE fill:#fce4ec
    style RE fill:#f3e5f5
    style SM fill:#e8f5e9
    style AL fill:#fff8e1
    style ES fill:#e0f2f1
    style DE fill:#fbe9e7
    style CFG fill:#f5f5f5
```

### Request Lifecycle

```
POST /workflow/start
     │
     ▼
┌─────────────────┐
│ Idempotency     │──→ Duplicate? Return cached result
│ Check           │
└────────┬────────┘
         │ New request
         ▼
┌─────────────────┐
│ Load Workflow    │──→ Read steps from workflows.yaml
│ Config           │
└────────┬────────┘
         │
         ▼
┌─────────────────┐     ┌─────────────┐
│ Execute Steps   │────→│ Audit Trail │
│ (sequential)    │     └─────────────┘
│                 │
│  ┌─ validate    │     ┌─────────────┐
│  ├─ rule_check ─│────→│ Rule Engine │
│  ├─ ext_call   ─│────→│ Ext Service │
│  ├─ decision    │     └─────────────┘
│  └─ notify      │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ Decision Engine │──→ Approve / Reject + Reasons
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ Return Response │──→ Status, decision, step results
└─────────────────┘
```

---

## 🚀 Quick Start

### Prerequisites

- Python 3.12+
- pip

### Install & Run

```bash
# Clone the repository
git clone https://github.com/your-org/decision-workflow-system.git
cd decision-workflow-system

# Create virtual environment
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # Linux/macOS

# Install dependencies
pip install -r requirements.txt

# Start the server
python -m uvicorn app.main:app --reload

# Open API docs
# → http://localhost:8000/docs
```

### Docker

```bash
docker-compose up --build
```

---

## 📡 API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/workflow/start` | Start a new workflow |
| `GET` | `/workflow/{id}` | Get workflow status |
| `GET` | `/workflow/{id}/audit` | Get audit trail |
| `GET` | `/workflow/{id}/decision` | Get decision explanation |
| `POST` | `/workflow/{id}/retry` | Retry a failed workflow |
| `GET` | `/workflows` | List available workflows |
| `GET` | `/rules` | List configured rules |
| `POST` | `/config/reload` | Hot-reload YAML configs |
| `GET` | `/health` | Health check |

### Example: Start an Application Approval

```bash
curl -X POST http://localhost:8000/workflow/start \
  -H "Content-Type: application/json" \
  -d '{
    "workflow_name": "application_approval",
    "input_data": {
      "applicant_name": "John Doe",
      "credit_score": 720,
      "annual_income": 85000,
      "loan_amount": 25000,
      "employment_status": "employed"
    },
    "idempotency_key": "app-john-001"
  }'
```

### Example Response (abbreviated)

```json
{
  "id": "a1b2c3d4-...",
  "workflow_name": "application_approval",
  "status": "completed",
  "final_decision": "approved",
  "decision_reasons": [
    "Application APPROVED — all steps and rules passed successfully.",
    "✓ Rule 'credit_score_minimum' passed",
    "✓ Rule 'income_minimum' passed"
  ],
  "step_results": [ ... ],
  "total_steps": 7
}
```

---

## ⚙️ Configuration System

### How It Works

All business logic is driven by **two YAML files** — change thresholds, add rules, or modify workflows **without touching code**.

### `config/workflows.yaml`

```yaml
workflows:
  application_approval:
    steps:
      - name: validate_input
        type: validate
        required_fields: [applicant_name, credit_score, ...]
      - name: check_credit_score
        type: rule_check
        rules: [credit_score_minimum, credit_score_excellent]
      - name: fraud_detection
        type: external_call
        external_service: fraud_detection
        max_retries: 3
      - name: approval_decision
        type: decision
```

### `config/rules.yaml`

```yaml
rules:
  credit_score_minimum:
    field: credit_score
    operator: ">="
    value: 600                    # ← Change this, no code needed
    error_message: "Credit score below minimum"
    severity: error
```

### Available Rule Operators

`>=`, `<=`, `>`, `<`, `==`, `!=`, `in`, `not_in`, `contains`, `between`

### Hot-Reload

```bash
# Edit YAML files, then reload without restart:
curl -X POST http://localhost:8000/config/reload
```

---

## 🧪 Running Tests

```bash
# Run all tests with coverage
python -m pytest tests/ -v --tb=short --cov=app

# Run specific test modules
python -m pytest tests/test_rule_engine.py -v
python -m pytest tests/test_api.py -v
```

### Test Coverage

| Module | Tests |
|---|---|
| Rule Engine | Operators, composites, severity, edge cases |
| Workflow Engine | Happy path (3 workflows), failures, decisions |
| State Manager | CRUD, transitions, terminal states |
| Idempotency | Duplicates, key generation, uniqueness |
| Retry Manager | Success, retry-then-pass, exhaustion, async |
| API Integration | All 9 endpoints, error codes, schemas |

---

## 📂 Project Structure

```
decision-workflow-system/
├── app/
│   ├── api/              # REST API layer (routes, middleware, DI)
│   ├── core/             # Config, retry, idempotency, exceptions, logging
│   ├── engine/           # Workflow, rule, and decision engines
│   ├── models/           # Pydantic data models
│   ├── services/         # External service & notification simulators
│   ├── state/            # State management with persistence
│   ├── audit/            # Audit trail recording
│   └── workflows/        # YAML config loader
├── config/               # YAML workflow & rule definitions
├── tests/                # Comprehensive test suite
├── examples/             # Example API request payloads
├── scripts/              # Run, test, and seed scripts
├── Dockerfile            # Container definition
├── docker-compose.yml    # Orchestration
└── architecture.md       # Detailed architecture document
```

---

## 🔮 Future Improvements

- **Database backend** — Replace in-memory state with PostgreSQL/Redis
- **Async workflow execution** — Non-blocking step execution with Celery or asyncio tasks
- **Workflow versioning** — Track config changes and support rollback
- **Role-based access** — Admin vs. operator permissions
- **Webhook notifications** — Real HTTP callbacks instead of simulation
- **DAG-based workflows** — Support parallel branches and conditional paths
- **Metrics & monitoring** — Prometheus metrics and Grafana dashboards
- **Web UI dashboard** — Visual workflow builder and monitoring

---

## 📄 License

MIT License — see [LICENSE](LICENSE) for details.
