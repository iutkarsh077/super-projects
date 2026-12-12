import asyncio
import logging
import os
import uuid
from collections import defaultdict
from typing import Annotated, Literal

import httpx
from dotenv import load_dotenv
from fastapi import Cookie, Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from langgraph.types import Command
from pydantic import BaseModel, EmailStr, Field, model_validator

load_dotenv()

from agent import Context, graph  # noqa: E402  (after load_dotenv)

log = logging.getLogger("email-agent")

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=[os.getenv("CLIENT_URL", "http://localhost:3000")],
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

# Stops two quick clicks on the same draft from sending it twice
locks: defaultdict[str, asyncio.Lock] = defaultdict(asyncio.Lock)


class User(BaseModel):
    id: str
    token: str


async def current_user(token: Annotated[str | None, Cookie()] = None) -> User:
    """Asks the Express server whether the session cookie is valid."""
    if not token:
        raise HTTPException(401, "Please sign in with Google")

    url = os.getenv("EXPRESS_URL", "http://localhost:4000") + "/me"
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            res = await client.get(url, headers={"Cookie": f"token={token}"})
    except httpx.HTTPError:
        raise HTTPException(502, "Cannot reach the Express server")

    if not res.is_success:
        raise HTTPException(401, "Please sign in with Google")
    return User(id=res.json()["data"]["sub"], token=token)


class DraftRequest(BaseModel):
    to: EmailStr
    prompt: str = Field(min_length=1, max_length=4000)


class ResumeRequest(BaseModel):
    thread_id: str
    action: Literal["approve", "revise", "reject"]
    subject: str = Field(default="", max_length=500)
    body: str = Field(default="", max_length=50_000)
    feedback: str = Field(default="", max_length=4000)

    @model_validator(mode="after")
    def check_fields(self):
        if self.action != "reject" and not (self.subject.strip() and self.body.strip()):
            raise ValueError("subject and body are required")
        if self.action == "revise" and not self.feedback.strip():
            raise ValueError("feedback is required")
        return self


def config_for(thread_id: str):
    return {"configurable": {"thread_id": thread_id}}


async def thread_view(thread_id: str):
    snapshot = await graph.aget_state(config_for(thread_id))
    values = snapshot.values
    return {
        "thread_id": thread_id,
        "status": "awaiting_approval" if snapshot.next == ("approval",) else values.get("status"),
        **{key: values.get(key) for key in ("to", "subject", "body", "error", "message_id")},
    }


@app.post("/agent/draft")
async def create_draft(req: DraftRequest, user: Annotated[User, Depends(current_user)]):
    thread_id = str(uuid.uuid4())
    try:
        await graph.ainvoke(
            {"owner": user.id, "to": req.to, "prompt": req.prompt},
            config_for(thread_id),
            context=Context(token=user.token),
        )
    except Exception as exc:
        log.error("Draft failed: %r", exc)
        raise HTTPException(502, "Could not write the draft. Check the FastAPI logs.")
    return await thread_view(thread_id)


@app.post("/agent/resume")
async def resume(req: ResumeRequest, user: Annotated[User, Depends(current_user)]):
    config = config_for(req.thread_id)
    snapshot = await graph.aget_state(config)
    if snapshot.values.get("owner") != user.id:
        raise HTTPException(404, "Draft not found. Please create a new one.")

    async with locks[req.thread_id]:
        snapshot = await graph.aget_state(config)
        if snapshot.next != ("approval",):
            raise HTTPException(409, "This email has already been sent or cancelled")

        await graph.ainvoke(
            Command(resume=req.model_dump(exclude={"thread_id"})),
            config,
            context=Context(token=user.token),
        )
        return await thread_view(req.thread_id)
