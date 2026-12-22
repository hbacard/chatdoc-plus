"""A stand-in for Ollama or vLLM: deterministic, no model needed.

Embeddings are word counts, so texts that share words are close. The chat side calls `reply`, which
a test can replace. A reply is text, a tool call `("tool_name", {...})`, or an HTTP status to fail with.
"""

import asyncio
import json
import re
import threading
import time
import zlib
from collections.abc import Callable
from typing import Any

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, StreamingResponse

Reply = str | tuple[str, dict[str, Any]] | int


def default_reply(body: dict[str, Any]) -> Reply:
    """Quote the first passage."""
    prompt = body["messages"][-1]["content"]
    if "You introduce a document" in str(body["messages"][0]["content"]):
        return "A short summary.\n? What is this about?\n? Who wrote it?\n? Why does it matter?"
    match = re.search(r"\[(\d+)\] \(.*?\)\n(.+)", str(prompt))
    return f"{match[2][:200]} [{match[1]}]" if match else "Hello! How can I help?"


def embed(text: str) -> list[float]:
    vector = [0.01] * 128
    for word in re.findall(r"\w+", text.lower()):
        vector[zlib.crc32(word.encode()) % 128] += 1
    return vector


class FakeLLM:
    def __init__(self) -> None:
        self.reply: Callable[[dict[str, Any]], Reply] = default_reply
        self.models = ["bge-m3:latest", "tiny-chat"]
        self.ollama = True
        self.capabilities = ["completion", "tools"]
        self.context: int | None = 16384
        self.embeddings_down = False
        self.delay = 0.0
        self.requests: list[dict[str, Any]] = []
        self.app = self._build()
        self._server: uvicorn.Server | None = None

    @property
    def url(self) -> str:
        assert self._server
        port = self._server.servers[0].sockets[0].getsockname()[1]
        return f"http://127.0.0.1:{port}/v1"

    def start(self, port: int = 0) -> None:
        config = uvicorn.Config(self.app, host="127.0.0.1", port=port, log_level="error")
        self._server = uvicorn.Server(config)
        threading.Thread(target=self._server.run, daemon=True).start()
        while not self._server.started:
            time.sleep(0.01)

    def stop(self) -> None:
        if self._server:
            self._server.should_exit = True

    def _build(self) -> FastAPI:
        app = FastAPI()

        @app.get("/v1/models")
        async def models() -> Any:
            return {"object": "list", "data": [{"id": m, "object": "model"} for m in self.models]}

        @app.get("/api/version")
        async def version() -> Any:
            return {"version": "0.0"} if self.ollama else JSONResponse({}, 404)

        @app.post("/api/show")
        async def show() -> Any:
            return {"capabilities": self.capabilities}

        @app.get("/api/ps")
        async def ps() -> Any:
            loaded = [{"name": m, "context_length": self.context} for m in self.models]
            return {"models": loaded if self.context else []}

        @app.post("/v1/embeddings")
        async def embeddings(request: Request) -> Any:
            if self.embeddings_down:
                return JSONResponse({"error": {"message": "model not found"}}, 404)
            texts = (await request.json())["input"]
            data = [
                {"object": "embedding", "index": i, "embedding": embed(t)}
                for i, t in enumerate(texts)
            ]
            return {
                "object": "list",
                "data": data,
                "model": "m",
                "usage": {"prompt_tokens": 1, "total_tokens": 1},
            }

        @app.post("/v1/chat/completions")
        async def chat(request: Request) -> Any:
            body = await request.json()
            self.requests.append(body)
            reply = self.reply(body)
            if isinstance(reply, int):
                message = f"{body['model']} does not support tools"
                return JSONResponse({"error": {"message": message}}, reply)
            base = {"id": "x", "created": 0, "model": body["model"]}
            if isinstance(reply, tuple):
                function = {"name": reply[0], "arguments": json.dumps(reply[1])}
                call = {
                    "index": 0,
                    "id": f"c{len(self.requests)}",
                    "type": "function",
                    "function": function,
                }
                deltas, finish = [{"role": "assistant", "tool_calls": [call]}], "tool_calls"
            else:
                deltas = [
                    {"role": "assistant", "content": w} for w in re.findall(r"\s*\S+\s*", reply)
                ]
                finish = "stop"
            if not body.get("stream"):
                content = reply if isinstance(reply, str) else None
                message = {"role": "assistant", "content": content}
                choice = {"index": 0, "message": message, "finish_reason": finish}
                return {**base, "object": "chat.completion", "choices": [choice]}

            async def stream() -> Any:
                for delta in [*deltas, None]:
                    await asyncio.sleep(self.delay)
                    choice = {
                        "index": 0,
                        "delta": delta or {},
                        "finish_reason": None if delta else finish,
                    }
                    chunk = {**base, "object": "chat.completion.chunk", "choices": [choice]}
                    yield f"data: {json.dumps(chunk)}\n\n"
                yield "data: [DONE]\n\n"

            return StreamingResponse(stream(), media_type="text/event-stream")

        return app
