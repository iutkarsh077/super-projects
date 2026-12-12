"""LangGraph email agent: draft -> human approval -> send.

    START -> draft -> approval --approve--> send --ok------> END
               ^          |  ^                |
               +--revise--+  +----failed------+
                          +--reject--> END

The model only writes the subject and body. The recipient comes from the user,
and nothing is sent until the user approves.
"""
import logging
import os
from dataclasses import dataclass
from functools import lru_cache
from typing import Literal, TypedDict

import httpx
from langchain_anthropic import ChatAnthropic
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from langgraph.types import Command, interrupt
from pydantic import BaseModel, Field

log = logging.getLogger("email-agent")

SYSTEM_PROMPT = """You draft emails that the user will review before sending.
Write a subject line and a plain-text body based on the user's request.
Use only facts from the request. Do not invent names, dates or figures, and do
not leave placeholders such as [Name] - write around anything you don't know."""


class EmailDraft(BaseModel):
    subject: str = Field(description="Subject line of the email")
    body: str = Field(description="Plain-text body of the email")


class State(TypedDict, total=False):
    owner: str  # id of the signed-in user who started the thread
    to: str
    prompt: str
    subject: str
    body: str
    feedback: str
    status: str
    error: str | None
    message_id: str


@dataclass
class Context:
    """Per-request values. Never saved in the checkpoint."""

    token: str  # session cookie, forwarded to the Express server


@lru_cache
def drafting_model():
    llm = ChatAnthropic(
        model=os.getenv("ANTHROPIC_MODEL", "claude-opus-5-5"),
        max_tokens=16000,
        # If a safety classifier declines, retry on a fallback model
        betas=["server-side-fallback-2026-07-01"],
        model_kwargs={"fallbacks": "default"},
    )
    # json_schema, because this model rejects the forced tool call LangChain uses by default
    return llm.with_structured_output(EmailDraft, method="json_schema", include_raw=True)


async def write_draft(state: State) -> EmailDraft:
    messages = [("system", SYSTEM_PROMPT), ("human", state["prompt"])]
    if state.get("feedback"):
        current = f"Subject: {state['subject']}\n\n{state['body']}"
        messages += [("ai", current), ("human", f"Revise the draft: {state['feedback']}")]

    result = await drafting_model().ainvoke(messages)

    if result["raw"].response_metadata.get("stop_reason") == "refusal":
        raise ValueError("The model declined to write this email")
    if result["parsed"] is None:
        raise ValueError("The model did not return a complete draft")
    return result["parsed"]


async def draft(state: State):
    try:
        email = await write_draft(state)
    except Exception as exc:
        # A failed revision keeps the previous draft; a failed first draft is an error
        if not state.get("subject"):
            raise
        log.error("Revision failed: %s", exc)
        return {"error": "Could not revise the draft. Please try again."}
    return {"subject": email.subject, "body": email.body, "error": None}


def approval(state: State) -> Command[Literal["send", "draft", "__end__"]]:
    # Pauses the graph here until the API resumes it with the user's decision
    decision = interrupt({key: state.get(key) for key in ("to", "subject", "body", "error")})

    if decision["action"] == "approve":
        # Send what the user saw, including any edits they made
        return Command(goto="send", update={"subject": decision["subject"], "body": decision["body"]})
    if decision["action"] == "revise":
        return Command(
            goto="draft",
            update={
                "subject": decision["subject"],
                "body": decision["body"],
                "feedback": decision["feedback"],
            },
        )
    return Command(goto=END, update={"status": "rejected"})


async def send(state: State, runtime: Runtime[Context]) -> Command[Literal["approval", "__end__"]]:
    """Sends through the Express server, which holds the user's Gmail tokens."""
    url = os.getenv("EXPRESS_URL", "http://localhost:4000") + "/send-email"
    payload = {"to": state["to"], "subject": state["subject"], "text": state["body"]}

    try:
        async with httpx.AsyncClient(timeout=30) as client:
            res = await client.post(url, json=payload, headers={"Cookie": f"token={runtime.context.token}"})
        res.raise_for_status()
        message_id = res.json()["messageId"]
    except httpx.HTTPStatusError as exc:
        log.error("Send failed: %s", exc)
        reason = "please sign in with Google again" if exc.response.status_code == 401 else "the mail server rejected it"
        return Command(goto="approval", update={"error": f"Email not sent: {reason}."})
    except Exception as exc:
        log.error("Send failed: %r", exc)
        error = "Could not confirm the send. Check your Gmail Sent folder before trying again."
        return Command(goto="approval", update={"error": error})

    return Command(goto=END, update={"status": "sent", "message_id": message_id, "error": None})


builder = StateGraph(State, context_schema=Context)
builder.add_node("draft", draft)
builder.add_node("approval", approval)
builder.add_node("send", send)
builder.add_edge(START, "draft")
builder.add_edge("draft", "approval")

# Kept in memory: pending drafts are lost when the server restarts
graph = builder.compile(checkpointer=InMemorySaver())
