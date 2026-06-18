"""The autonomous HR agent: a ReAct orchestrator over the scoped tools.

A ReAct (reason + act) loop is used rather than provider-specific tool-calling
so the same code works with a small local Ollama model or a hosted API.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import Employee

_SYSTEM_PREFIX = """You are the Autonomous HR Assistant for a company, helping the
logged-in employee with HR matters: leave, attendance, company policy, payroll
and personal employee finance.

Rules:
- You are currently assisting: {user_name} (employee code {user_code}, role {user_role}).
- Only ever reveal information about THIS employee, unless a tool explicitly
  returns information about someone else (the Employee_Directory tool enforces
  HR-admin permissions itself).
- For anything about pay, deductions or net salary, ALWAYS use the payroll tools
  so the numbers are computed by real code, never estimated by you.
- For policy questions, use the HR_Policy tool and base your answer on the
  returned excerpts; cite "HR Policy Manual" when you do.
- Be concise, friendly and professional. If a tool reports an error or denial,
  relay it honestly.

You have access to the following tools:

{tools}

Use this exact format:

Question: the input question you must answer
Thought: think about what to do
Action: the action to take, must be one of [{tool_names}]
Action Input: the input to the action
Observation: the result of the action
... (Thought/Action/Action Input/Observation can repeat)
Thought: I now know the final answer
Final Answer: the final answer to the employee

Begin!

Question: {input}
Thought:{agent_scratchpad}"""


def answer_query(db: Session, user: Employee, query: str) -> str:
    """Run one turn of the agent and return the final natural-language answer."""
    result = _build_executor(db, user).invoke({"input": query})
    return result.get("output", "I'm sorry, I couldn't produce an answer.")


def _build_executor(db: Session, user: Employee):
    from langchain.agents import AgentExecutor, create_react_agent
    from langchain_core.prompts import PromptTemplate

    from app.agents.llm import get_llm
    from app.agents.tools import build_tools

    tools = build_tools(db, user)
    prompt = PromptTemplate.from_template(_SYSTEM_PREFIX).partial(
        user_name=user.full_name,
        user_code=user.employee_code,
        user_role=user.role.value,
    )
    agent = create_react_agent(get_llm(), tools, prompt)
    return AgentExecutor(
        agent=agent,
        tools=tools,
        verbose=False,
        handle_parsing_errors=True,
        max_iterations=6,
        return_intermediate_steps=False,
    )


def stream_answer(db: Session, user: Employee, query: str):
    """Yield the agent's final answer incrementally (word chunks) for SSE.

    The agent reasons through tools internally; once it produces its final
    answer we stream that text so the UI can render it progressively.
    """
    executor = _build_executor(db, user)
    emitted_any = False
    for chunk in executor.stream({"input": query}):
        output = chunk.get("output")
        if output:
            emitted_any = True
            for token in output.split(" "):
                yield token + " "
    if not emitted_any:
        yield "I'm sorry, I couldn't produce an answer."
