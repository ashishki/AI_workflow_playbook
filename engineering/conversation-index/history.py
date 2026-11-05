"""Conservative readers for persisted Codex and Claude JSONL transcripts.

This is intentionally NOT a general trace reader: no tools, reasoning, hidden
instructions, agent chats, or intermediate assistant commentary enter the index.
Unknown record shapes fail closed until supported by an observed fixture.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Iterator

MAX_LINE = 8 * 1024 * 1024
MAX_TEXT = 250_000


def records(path: Path) -> Iterator[dict]:
    """Read complete persisted lines; never interpret partial trailing writes."""
    with path.open("rb") as stream:
        while True:
            line = stream.readline(MAX_LINE + 1)
            if not line:
                break
            if len(line) > MAX_LINE:
                raise ValueError("Oversized transcript line; not indexed")
            if not line.endswith(b"\n"):
                break
            try:
                obj = json.loads(line)
            except (ValueError, UnicodeError) as exc:
                raise ValueError("Malformed complete JSONL line; keeping previous index") from exc
            if isinstance(obj, dict):
                yield obj


def text_parts(value: object, kinds: tuple[str, ...]) -> str:
    if isinstance(value, str):
        return value.strip()[:MAX_TEXT]
    if not isinstance(value, list):
        return ""
    pieces = []
    for part in value:
        if not isinstance(part, dict):
            continue
        if part.get("type") in kinds and isinstance(part.get("text"), str):
            pieces.append(part["text"])
    return "\n".join(pieces).strip()[:MAX_TEXT]


def _add(out: list[dict], role: str, text: str, stamp: str | None, order: int | None = None) -> None:
    if text.strip():
        item = {"role": role, "text": text, "timestamp": stamp or ""}
        if order is not None:
            item["_order"] = order
        out.append(item)


def codex(path: Path, *, finalized: bool = False) -> dict:
    session_id = path.stem
    project = ""
    event_users: list[dict] = []
    event_final: list[dict] = []
    raw_users: list[dict] = []
    raw_final: list[dict] = []
    subagent = False
    for order, record in enumerate(records(path)):
        kind, payload = record.get("type"), record.get("payload")
        if not isinstance(payload, dict):
            continue
        timestamp = record.get("timestamp")
        if kind == "session_meta":
            session_id = str(payload.get("id") or payload.get("session_id") or session_id)
            project = str(payload.get("cwd") or "")
            src = payload.get("source")
            if isinstance(src, str) and "subagent" in src.casefold():
                subagent = True
            if isinstance(src, dict) and (
                src.get("subagent") is not None or src.get("subagent_id") is not None
                or src.get("type") in {"subagent", "subagent_thread"}
            ):
                subagent = True
            if payload.get("parent_thread_id"):
                subagent = True
        elif kind == "event_msg":
            subtype = payload.get("type")
            if subtype == "user_message" and isinstance(payload.get("message"), str):
                _add(event_users, "user", payload["message"], timestamp, order)
            elif subtype == "agent_message" and payload.get("phase") in {
                "final_answer", "final"
            }:
                _add(event_final, "assistant", str(payload.get("message") or ""), timestamp, order)
        elif kind == "response_item" and payload.get("type") == "message":
            role = payload.get("role")
            if role == "user":
                meta = payload.get("internal_chat_message_metadata_passthrough")
                if isinstance(meta, dict) and meta.get("content_item_kinds") == ["user.text"]:
                    _add(raw_users, "user", text_parts(payload.get("content"), ("input_text",)), timestamp, order)
            elif role == "assistant" and payload.get("phase") in {
                "final", "final_answer"
            }:
                _add(raw_final, "assistant", text_parts(payload.get("content"), ("output_text",)), timestamp, order)
    # Representations can be mixed across a file. Never discard one sequence
    # merely because another exists: ambiguous alignment risks overwriting
    # previously indexed positions. Fail closed until the format is understood.
    if subagent:
        return {"session_id": session_id, "project": project, "messages": []}
    for events, raw in ((event_users, raw_users), (event_final, raw_final)):
        if events and raw and [m["text"] for m in events] != [m["text"] for m in raw]:
            raise ValueError("Ambiguous mixed Codex message representations")
    users = event_users or raw_users
    final = event_final or raw_final
    # Persisted order remains meaningful even when timestamps are missing/equal.
    messages = users + final
    messages.sort(key=lambda item: item["_order"])
    for message in messages:
        del message["_order"]
    return {"session_id": session_id, "project": project, "messages": messages}


def claude(path: Path, *, finalized: bool = False) -> dict:
    session_id = path.stem
    project = ""
    messages: list[dict] = []
    seen_users: set[str] = set()
    seen_assistants: set[str] = set()
    for rec in records(path):
        if rec.get("isSidechain") or rec.get("isMeta") or rec.get("isApiErrorMessage"):
            continue
        if rec.get("agentId") or rec.get("isSubagent"):
            continue
        if isinstance(rec.get("sessionId"), str):
            session_id = rec["sessionId"]
        if isinstance(rec.get("cwd"), str):
            project = rec["cwd"]
        role = rec.get("type")
        msg = rec.get("message")
        if not isinstance(msg, dict):
            continue
        if role == "user":
            # Tool results are not typed user messages.
            content = msg.get("content")
            if isinstance(content, list) and any(
                isinstance(x, dict) and x.get("type") == "tool_result"
                for x in content
            ):
                continue
            text = text_parts(content, ("text",))
            key = str(rec.get("uuid") or (rec.get("timestamp"), text))
            if key in seen_users or not text:
                continue
            seen_users.add(key)
            _add(messages, "user", text, rec.get("timestamp"))
        elif role == "assistant":
            content = msg.get("content")
            text = text_parts(content, ("text",))
            if not text:
                continue
            key = str(rec.get("uuid") or (msg.get("id"), text))
            if key in seen_assistants:
                continue
            seen_assistants.add(key)
            # A following user message, Stop hook, or idle time does not prove
            # that an assistant fragment was a completed answer.
            if msg.get("stop_reason") == "end_turn":
                _add(messages, "assistant", text, rec.get("timestamp"))
    return {"session_id": session_id, "project": project, "messages": messages}


READERS = {"codex": codex, "claude": claude}


def parse(path: Path, provider: str, *, finalized: bool = False) -> dict:
    if provider not in READERS:
        raise ValueError("Unsupported provider")
    if path.suffix != ".jsonl" or not path.is_file():
        raise ValueError("Expected persisted JSONL file")
    if path.name.startswith("agent-") or "subagents" in path.parts:
        return {"session_id": path.stem, "project": "", "messages": []}
    return READERS[provider](path, finalized=finalized)
