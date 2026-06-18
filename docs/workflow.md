# Autonomous HR Agent — System Workflow

> Converted from the original design document
> (`Autonomous HR Agentic Chatbot System Workflow.docx`). The implementation in
> this repository extends the original prototype with a real database, RBAC,
> finance/payroll agents and an on-premise deployment.

## Frontend interactions
1. **User signs in** — the employee logs in with their work email and password.
2. **Web interface shows the chat UI** — the SPA initializes the assistant.

## Backend authentication
3. **Credentials verified** — the backend validates the password and issues a
   signed JWT carrying the employee's id and role.

## Chat session
4. **Messages exchanged** — the SPA and backend exchange chat turns in real time;
   each turn is persisted for history/audit.

## Autonomous agent logic
5. **Agent prompts the LLM** — the ReAct orchestrator reasons about the request.
6. **Agent invokes tools as needed** — it selects one or more scoped tools.

## Tools and data sources
7. **HR Policy tool → FAISS** — policy questions retrieve passages from the
   locally-embedded HR manual.
8. **Employee Data tool → PostgreSQL** — personal data is read from the database,
   *scoped to the logged-in user* (HR admins may query others).
9. **Payroll/Finance tools → payroll engine** — pay, deductions, 13th-month and
   encashment are computed by deterministic code.
10. **Calculator** — safe arithmetic.

## Chat workflow execution
11. The authenticated user query is sent to the backend.
12. The agent decides which tool(s) to call.
13. The LLM consolidates tool outputs into a natural-language answer.
14. The answer is returned to the chat display and stored.

## Summary
User authenticates → assistant session starts → agent orchestrates tools and the
LLM → data is queried/updated as needed → a grounded response is returned.
