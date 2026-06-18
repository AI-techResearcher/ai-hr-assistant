# 🤖 Autonomous HR Assistant

> An on-premise, agentic HR platform that automates routine HR work — leave,
> payroll, policy and employee finance — so employees get answers in seconds and
> HR teams stop drowning in repetitive requests.

![CI](https://github.com/AI-techResearcher/ai-hr-assistant/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/python-3.11-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-backend-009688)
![License](https://img.shields.io/badge/license-MIT-green)

The assistant pairs a **conversational AI agent** with a **real relational HR
database** and a **deterministic payroll engine**. It is designed to be deployed
**inside an organization's own network**: the default LLM runs locally via
Ollama, embeddings are computed on-device, and PostgreSQL stores everything on
the host — **no employee data ever has to leave the premises.**

---

## ✨ What it does

| For employees | For HR / managers |
| --- | --- |
| Ask HR questions in plain language, 24/7 | Company-wide HR analytics dashboard |
| Check leave balances & **file leave instantly** | One-click **leave approvals** |
| See an explained **payslip** + download PDF | Headcount, probation & payroll roll-ups |
| Estimate **13th-month pay** | Audit trail of sensitive actions |
| File **reimbursement** claims, view loans | Role-based access control |

### The agent's tools (all scoped to the logged-in user)
- **HR Policy (RAG)** — answers grounded in the company policy manual via FAISS.
- **My Profile / My Leave Balances** — personal records from PostgreSQL.
- **File Leave Request** — actually creates a request row (real automation).
- **Payroll & 13th-month** — net pay with **SSS, PhilHealth, Pag-IBIG and BIR
  withholding tax**, computed by tested code (never hallucinated by the LLM).
- **Employee Directory** — HR-admin only; non-admins are denied (privacy by design).
- **Calculator** — safe arithmetic.

---

## 🏗️ Architecture

A clean 3-tier system. Full diagram and request lifecycle in
[`docs/architecture.md`](docs/architecture.md).

```
SPA (nginx)  ──/api──►  FastAPI backend  ──►  PostgreSQL
                              │  └────────►  FAISS policy index
                              └──►  LLM: Ollama (local)  ·or·  OpenAI/OpenRouter
```

**Stack:** FastAPI · SQLAlchemy 2 · PostgreSQL · Alembic · LangChain (ReAct
agent) · FAISS + sentence-transformers · JWT/bcrypt · fpdf2 · SSE streaming ·
Tailwind-style SPA · Docker Compose · GitHub Actions CI.

---

## 📸 Screenshots

| Sign in | Ask HR (agent chat) |
| --- | --- |
| ![Login](docs/screenshots/01-login.png) | ![Chat](docs/screenshots/02-chat.png) |

| Leave self-service | Payslip & deductions |
| --- | --- |
| ![Leave](docs/screenshots/03-leave.png) | ![Payslip](docs/screenshots/04-payslip.png) |

| Employee finance | HR analytics dashboard |
| --- | --- |
| ![Finance](docs/screenshots/05-finance.png) | ![Dashboard](docs/screenshots/06-dashboard.png) |

## 🚀 Quick start (Docker)

```bash
git clone https://github.com/AI-techResearcher/ai-hr-assistant.git
cd ai-hr-assistant
cp .env.example .env            # then edit secrets

# Option A — fully local LLM (recommended, on-prem):
docker compose --profile local-llm up -d --build
docker compose exec ollama ollama pull llama3.1   # one-time model download

# Option B — use a hosted API instead (set LLM_PROVIDER=openai + key in .env):
docker compose up -d --build
```

Open **http://localhost:8080** and sign in with a demo account below.

### 🔑 Demo logins (password `Welcome123!`)
| Role | Email |
| --- | --- |
| Employee | `alexander.verdad@nexora.ph` |
| HR admin | `grace.lim@nexora.ph` |
| Manager | `richard.santos@nexora.ph` |

> Try: *"How many vacation leaves do I have left?"*, *"What's the policy on
> unused vacation leave?"*, *"Show my net pay this month"*,
> *"File 2 days vacation leave from 2026-07-06 to 2026-07-07"*.

---

## 🏢 In-house / on-premise deployment

This project is built to run on a single organizational server with no external
dependencies:

- **Local LLM** — `LLM_PROVIDER=ollama` keeps inference on your hardware. After a
  one-time `ollama pull`, the stack runs **air-gapped**.
- **Local data** — PostgreSQL and the FAISS index live in Docker volumes on the
  host; back them up like any other server data.
- **No hard-coded secrets** — all credentials come from `.env`.
- **Reverse proxy** — nginx terminates the browser connection and forwards
  `/api` internally; only port `8080` needs to be exposed on the LAN.

To switch the model, set `OLLAMA_MODEL` (e.g. `llama3.1`, `qwen2.5`, `mistral`).

---

## 🧪 Development & tests

```bash
cd backend
python -m venv .venv && . .venv/Scripts/activate   # Windows; use bin/activate on *nix
pip install -r requirements-dev.txt
pytest -q          # payroll math, leave rules, auth & RBAC, API
ruff check .
```

The test suite runs on SQLite and **does not require the ML stack** — heavy
imports are lazy, so CI stays fast (see [`.github/workflows/ci.yml`](.github/workflows/ci.yml)).

**Run without Docker** (SQLite + SPA from one process, no Postgres needed):

```bash
cd backend && python run_local.py     # open http://127.0.0.1:8077
```

**Database migrations** are managed with Alembic:

```bash
cd backend
alembic upgrade head                       # apply migrations
alembic revision --autogenerate -m "msg"   # create a new migration
```

---

## 📚 Project layout

```
backend/   FastAPI app — config, models, auth, routers, services, agents, seed, tests
frontend/  nginx + framework-free SPA (login, chat, leave, payslip, finance, dashboard)
docs/      architecture & workflow documentation
docker-compose.yml · Makefile · .env.example
```

---

## 🗺️ Roadmap

- ✅ Alembic migrations for schema evolution
- ✅ Server-Sent-Events streaming chat
- Attendance/timesheet ingestion and overtime auto-computation
- Configurable statutory rate packs for other countries
- Manager analytics: leave utilization & cost forecasting

---

## ⚠️ Disclaimer

Statutory contribution and tax figures use representative recent (2024–2025)
Philippine schedules for demonstration. **Verify against the latest
SSS / PhilHealth / HDMF / BIR circulars before any real payroll use.**

## 📜 License
MIT — see [LICENSE](LICENSE).
