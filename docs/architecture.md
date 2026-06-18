# Architecture

The Autonomous HR Assistant is a 3-tier system designed to run **entirely on an
organization's own server** — no employee data needs to leave the premises.

## System diagram

```mermaid
flowchart TD
    subgraph Client
        UI["Tailwind SPA<br/>(login, chat, leave, payslip, finance, dashboard)"]
    end

    subgraph Edge
        NGINX["nginx<br/>serves SPA + proxies /api"]
    end

    subgraph Backend["FastAPI backend"]
        AUTH["Auth & RBAC<br/>(JWT, bcrypt, roles)"]
        ROUTERS["REST routers<br/>employees · leave · payroll · finance · chat · admin"]
        AGENT["Autonomous agent<br/>(ReAct orchestrator)"]
        TOOLS["Scoped tools<br/>policy · my-data · leave · payroll · calculator"]
        SVC["Services<br/>PH payroll · leave engine · payslip PDF"]
    end

    subgraph Data
        PG[("PostgreSQL<br/>employees, leave, payroll, finance, audit")]
        FAISS[("FAISS index<br/>HR policy embeddings")]
    end

    subgraph LLM["LLM provider (configurable)"]
        OLLAMA["Ollama (local, default)"]
        API["OpenAI / OpenRouter (optional)"]
    end

    UI --> NGINX --> ROUTERS
    ROUTERS --> AUTH
    ROUTERS --> SVC --> PG
    ROUTERS --> AGENT --> TOOLS
    TOOLS --> SVC
    TOOLS --> FAISS
    AGENT --> OLLAMA
    AGENT -.optional.-> API
    AUTH --> PG
```

## Why this proves "in-house"

| Concern | Design choice |
| --- | --- |
| Data residency | PostgreSQL + FAISS run as local containers; volumes stay on the host. |
| LLM privacy | Default provider is **Ollama** — inference happens on the server; no prompt leaves the network. |
| Embeddings | Computed locally with `sentence-transformers` (no external API). |
| Secrets | Everything is read from environment variables; nothing is hard-coded. |
| Air-gap friendly | Pull the Ollama model once; afterwards the stack needs no internet. |

## Request lifecycle (chat)

1. The SPA sends the user's message + JWT to `POST /api/chat`.
2. The backend authenticates the JWT and resolves the employee + role.
3. The ReAct orchestrator builds **user-scoped** tools and reasons over them.
4. Tools read/write PostgreSQL or query the FAISS policy index — payroll math is
   always done by deterministic code, never by the LLM.
5. The final answer is persisted to `chat_messages` and returned to the SPA.

## Security model

- **Authentication:** signed JWTs; passwords hashed with bcrypt.
- **Authorization:** three roles — `employee`, `manager`, `hr_admin`. Tools and
  endpoints enforce row-level scoping (an employee can only see their own data).
- **Auditability:** sensitive actions (filing leave, approvals, reimbursements)
  are written to an `audit_log` table.
