"""Command line: `chatdoc-plus` starts the app, `chatdoc-plus doctor` checks the setup."""

import argparse
import asyncio
import logging
import os
import socket
import sys
import tempfile
import threading
import time
import webbrowser
from collections.abc import Callable
from pathlib import Path

import httpx
import uvicorn

from . import __version__
from .api import create_app
from .errors import AppError
from .index import index_key
from .llm import LLM, ServerInfo, explain
from .settings import Settings
from .store import Store


def _open_when_ready(url: str) -> None:
    for _ in range(120):
        try:
            if httpx.get(f"{url}/api/notebooks", timeout=1).is_success:
                webbrowser.open(url)
                return
        except httpx.HTTPError:
            pass
        time.sleep(0.25)


def _port_is_taken(host: str, port: int) -> bool:
    family = socket.AF_INET6 if ":" in host else socket.AF_INET
    with socket.socket(family, socket.SOCK_STREAM) as probe:
        if os.name != "nt":  # on Windows this option would let two apps share the port
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            probe.bind((host, port))
        except OSError:
            return True
    return False


def serve(settings: Settings, *, open_browser: bool) -> int:
    if _port_is_taken(settings.host, settings.port):
        print(f"Port {settings.port} is in use. Try: chatdoc-plus --port {settings.port + 1}")
        return 1
    local = settings.host in {"127.0.0.1", "0.0.0.0", "::", "::1", "localhost"}
    url = f"http://{'localhost' if local else settings.host}:{settings.port}"
    print(
        f"ChatDoc+ {__version__}  {url}\nDocuments are kept in {settings.data_dir}\nCtrl+C stops it"
    )
    if open_browser:
        threading.Thread(target=_open_when_ready, args=(url,), daemon=True).start()
    uvicorn.run(create_app(settings), host=settings.host, port=settings.port, log_level="warning")
    return 0


async def doctor(settings: Settings) -> int:
    """Check each part for real, and say how to fix what doesn't work."""
    failures = 0

    def report(ok: bool, label: str, fix: str = "") -> None:
        nonlocal failures
        failures += not ok
        print(f"{'ok  ' if ok else 'FAIL'}  {label}")
        if fix and not ok:
            print(f"      {fix}")

    print(f"ChatDoc+ {__version__}\n")
    data = settings.data_dir / "chatdoc.db"
    with tempfile.TemporaryDirectory() as empty:
        # Read the model chosen in the app, without creating a data folder just to run a check.
        store = Store(data if data.exists() else Path(empty) / "chatdoc.db")
        llm = LLM(settings, store)
        try:
            info = await llm.server_info()
            report(
                info.reachable,
                f"Model server at {settings.llm_base_url}{' (Ollama)' if info.is_ollama else ''}",
                "Start it, or set CHATDOC_LLM_BASE_URL. With a key: CHATDOC_LLM_API_KEY.",
            )
            name = llm.pick_chat_model(info)
            if info.reachable:
                await _check_chat(llm, info, name, report)
            try:
                size = len(await llm.embed_query("hello"))
                report(True, f"Embedding model {settings.embed_model} ({size} dimensions)")
            except Exception as exc:
                fix = f"With Ollama: ollama pull {settings.embed_model}"
                report(False, f"Embedding model {settings.embed_model}: {explain(exc)}", fix)
        finally:
            await llm.close()
            store.close()
    if settings.qdrant_url:
        try:
            key = settings.qdrant_api_key
            headers = {"api-key": key.get_secret_value()} if key else {}
            async with httpx.AsyncClient(headers=headers) as http:
                (
                    await http.get(f"{settings.qdrant_url.rstrip('/')}/collections")
                ).raise_for_status()
            report(True, f"Qdrant at {settings.qdrant_url} (collection {index_key(settings)})")
        except httpx.HTTPError as exc:
            report(False, f"Qdrant at {settings.qdrant_url}: {exc}", "Check CHATDOC_QDRANT_URL.")
    else:
        report(True, f"Qdrant embedded in {settings.data_dir / 'qdrant'}")
    print("\nEverything works." if not failures else f"\n{failures} problem(s) to fix.")
    return min(failures, 1)


async def _check_chat(
    llm: LLM, info: ServerInfo, name: str | None, report: Callable[..., None]
) -> None:
    from pydantic_ai import Agent

    if name is None:
        report(False, "No chat model on this server", "With Ollama: ollama pull qwen3.5:9b")
        return
    try:
        await Agent(llm.chat_model(info, name)).run("Reply with the word: ready")
        report(True, f"Chat model {name}")
    except Exception as exc:
        fix = f"With Ollama: ollama pull {name}"
        report(False, f"Chat model {name}: {explain(exc)}", fix)
        return
    if await llm.supports_tools(info, name) is False:
        print("      No tool support: each question gets one search, without follow-ups.")
    context, confirmed = await llm.context_size(info, name)
    if not confirmed:
        print(
            f"      Context window unknown, {context} tokens assumed. Set CHATDOC_CONTEXT_TOKENS."
        )
    elif context < 8000:
        print(f"      Context window of only {context} tokens. Better answers with more:")
        print("      OLLAMA_CONTEXT_LENGTH=16384 ollama serve (or the slider in Ollama's settings)")
    else:
        print(f"      Context window: {context} tokens")


def main() -> None:
    settings = Settings()
    parser = argparse.ArgumentParser(
        prog="chatdoc-plus", description="Chat with your documents on your own machine."
    )
    parser.add_argument("command", nargs="?", choices=["serve", "doctor"], default="serve")
    parser.add_argument("--host", default=settings.host)
    parser.add_argument("--port", type=int, default=settings.port)
    parser.add_argument("--data-dir", type=Path, default=settings.data_dir)
    parser.add_argument("--no-browser", action="store_true", help="don't open the browser")
    parser.add_argument("--version", action="version", version=f"ChatDoc+ {__version__}")
    args = parser.parse_args()
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s")
    settings = settings.model_copy(
        update={
            "host": args.host,
            "port": args.port,
            "data_dir": args.data_dir.expanduser().resolve(),
        }
    )
    try:
        if args.command == "doctor":
            sys.exit(asyncio.run(doctor(settings)))
        sys.exit(serve(settings, open_browser=not args.no_browser))
    except AppError as exc:
        sys.exit(exc.message)
