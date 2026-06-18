"""Run the full app locally without Docker/Postgres.

Uses a local SQLite database and serves the SPA from the same origin (the
static mount in app.main). Handy for quick demos and screenshots:

    python run_local.py        # then open http://127.0.0.1:8077
"""
import os

os.chdir(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("DATABASE_URL", "sqlite:///./local_demo.db")
os.environ.setdefault("LLM_PROVIDER", "ollama")

import uvicorn  # noqa: E402

if __name__ == "__main__":
    uvicorn.run("app.main:app", host="127.0.0.1", port=8077, reload=False)
