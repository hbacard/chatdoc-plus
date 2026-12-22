"""The web application: a small JSON API, and the interface as static files."""

import asyncio
import hashlib
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path, PurePath
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, FastAPI, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import __version__
from .chat import Chat
from .errors import AppError
from .index import VectorIndex
from .ingest import Ingestor
from .llm import LLM
from .parsing import PARSERS, ParsedDocument, parse, split_parts
from .security import LocalOnly
from .settings import Settings
from .store import Store
from .studio import Studio

WEB_DIR = Path(__file__).parent / "web"
UNTITLED = ""  # the interface shows its own "Untitled" in the user's language


class Services:
    def __init__(self, settings: Settings):
        settings.data_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.settings = settings
        self.index = VectorIndex(settings)
        self.store = Store(settings.data_dir / "chatdoc.db")
        self.llm = LLM(settings, self.store)
        self.ingestor = Ingestor(self.store, self.index, self.llm)
        self.chat = Chat(self.store, self.index, self.llm)
        self.studio = Studio(self.store, self.llm)

    def start(self) -> None:
        self.store.fail_unfinished_notes()
        self.ingestor.start()

    async def stop(self) -> None:
        await self.studio.stop()
        await self.ingestor.stop()
        await self.llm.close()
        await self.index.close()
        self.store.close()


def _services(request: Request) -> Services:
    return request.app.state.services


App = Annotated[Services, Depends(_services)]
Title = Annotated[str, Field(min_length=1, max_length=200)]


class TitleBody(BaseModel):
    title: Title


class PreferencesBody(BaseModel):
    chat_model: str


class TextSourceBody(BaseModel):
    title: Title
    text: str = Field(min_length=1, max_length=5_000_000)


class ChatBody(BaseModel):
    message: str = Field(min_length=1, max_length=20_000)
    source_ids: list[str]


class NoteBody(BaseModel):
    title: Title
    kind: Literal["briefing", "study_guide", "faq", "timeline"]
    source_ids: list[str]
    language: Literal["en", "fr"] = "en"


class SavedNoteBody(BaseModel):
    title: Title
    message_id: str


api = APIRouter(prefix="/api")


@api.get("/status")
async def status(app: App) -> dict[str, Any]:
    """What the app is connected to, and what is missing for it to work."""
    llm, settings = app.llm, app.settings
    info = await llm.server_info()
    separate = settings.embedding_url != settings.llm_base_url
    embeddings = await llm.server_info(embeddings=True) if separate else info
    chat_model = llm.pick_chat_model(info)
    context, confirmed = (
        await llm.context_size(info, chat_model) if chat_model and info.reachable else (0, False)
    )
    problems = []
    if not info.reachable:
        problems.append({"code": info.error, "detail": settings.llm_base_url})
    elif chat_model is None:
        problems.append({"code": "no_model", "detail": ""})
    elif not llm.has_model(info, chat_model):
        problems.append({"code": "model_missing", "detail": chat_model})
    if embeddings.reachable:
        # Some servers don't list every model they serve. Ollama does.
        if embeddings.is_ollama and not llm.has_model(embeddings, settings.embed_model):
            problems.append({"code": "embed_model_missing", "detail": settings.embed_model})
    elif separate:
        problems.append({"code": "embed_unreachable", "detail": settings.embedding_url})
    if confirmed and context < 8000 and not settings.context_tokens:
        problems.append({"code": "small_context", "detail": str(context)})
    return {
        "version": __version__,
        "is_ollama": info.is_ollama,
        "chat_model": chat_model,
        "chat_models": llm.chat_models(info),
        "embed_model": settings.embed_model,
        "file_types": sorted(PARSERS),
        "max_upload_mb": settings.max_upload_mb,
        "problems": problems,
    }


@api.put("/preferences", status_code=204)
async def set_preferences(app: App, body: PreferencesBody) -> None:
    app.store.set_preference("chat_model", body.chat_model)


# Notebooks


@api.get("/notebooks")
async def list_notebooks(app: App) -> list[dict[str, Any]]:
    return app.store.list_notebooks()


@api.post("/notebooks", status_code=201)
async def create_notebook(app: App) -> dict[str, Any]:
    return app.store.create_notebook(UNTITLED)


@api.get("/notebooks/{notebook_id}")
async def get_notebook(app: App, notebook_id: str) -> dict[str, Any]:
    return {
        **app.store.get_notebook(notebook_id),
        "sources": app.store.list_sources(notebook_id),
        "messages": app.store.list_messages(notebook_id),
        "notes": app.store.list_notes(notebook_id),
    }


@api.patch("/notebooks/{notebook_id}", status_code=204)
async def rename_notebook(app: App, notebook_id: str, body: TitleBody) -> None:
    app.store.get_notebook(notebook_id)
    app.store.rename_notebook(notebook_id, body.title)


@api.delete("/notebooks/{notebook_id}", status_code=204)
async def delete_notebook(app: App, notebook_id: str) -> None:
    source_ids = [source["id"] for source in app.store.list_sources(notebook_id)]
    for note in app.store.list_notes(notebook_id):
        app.studio.cancel(note["id"])
    app.store.delete_notebook(notebook_id)
    await app.index.delete_sources(source_ids)


# Sources


def _add_source(app: Services, notebook_id: str, name: str, document: ParsedDocument) -> Any:
    digest = hashlib.sha256("\f".join(document.pages).encode()).hexdigest()
    source = app.store.add_source(notebook_id, name, digest, document)
    notebook = app.store.get_notebook(notebook_id)
    if not notebook["title"] and not notebook["named"]:
        title = PurePath(name).stem.replace("_", " ").strip()[:200]
        app.store.rename_notebook(notebook_id, title or name, by_user=False)
    app.store.touch_notebook(notebook_id)
    app.ingestor.add(source["id"])
    return source


@api.post("/notebooks/{notebook_id}/sources", status_code=201)
async def upload_source(app: App, notebook_id: str, file: UploadFile) -> dict[str, Any]:
    app.store.get_notebook(notebook_id)
    limit = app.settings.max_upload_mb
    if file.size is None or file.size > limit * 1024 * 1024:
        raise AppError("too_large", f"This file is larger than {limit} MB", 413)
    name = PurePath((file.filename or "").replace("\\", "/")).name or "document"
    document = await asyncio.to_thread(parse, name, await file.read())
    return _add_source(app, notebook_id, name, document)


@api.post("/notebooks/{notebook_id}/sources/text", status_code=201)
async def add_text_source(app: App, notebook_id: str, body: TextSourceBody) -> dict[str, Any]:
    app.store.get_notebook(notebook_id)
    pages = split_parts(body.text)
    if not pages:
        raise AppError("no_text", "There is no text to add")
    return _add_source(app, notebook_id, body.title, ParsedDocument(pages, "part"))


@api.get("/sources/{source_id}/pages")
async def get_pages(app: App, source_id: str) -> list[dict[str, Any]]:
    app.store.get_source(source_id)
    return app.store.pages(source_id)


@api.patch("/sources/{source_id}", status_code=204)
async def rename_source(app: App, source_id: str, body: TitleBody) -> None:
    app.store.get_source(source_id)
    app.store.update_source(source_id, name=body.title)


@api.post("/sources/{source_id}/retry", status_code=204)
async def retry_source(app: App, source_id: str) -> None:
    if app.store.get_source(source_id)["status"] == "error":
        app.ingestor.add(source_id)


@api.delete("/sources/{source_id}", status_code=204)
async def delete_source(app: App, source_id: str) -> None:
    app.store.delete_source(source_id)
    await app.index.delete_sources([source_id])


# Conversation


@api.post("/notebooks/{notebook_id}/chat")
async def chat(app: App, notebook_id: str, body: ChatBody) -> StreamingResponse:
    """Stream the answer, one JSON event per line."""
    app.store.get_notebook(notebook_id)

    async def lines() -> AsyncIterator[str]:
        async for event in app.chat.answer(notebook_id, body.message, body.source_ids):
            yield json.dumps(event, ensure_ascii=False) + "\n"

    headers = {"Cache-Control": "no-store", "X-Accel-Buffering": "no"}
    return StreamingResponse(lines(), media_type="application/x-ndjson", headers=headers)


@api.delete("/notebooks/{notebook_id}/messages", status_code=204)
async def clear_messages(app: App, notebook_id: str) -> None:
    app.store.clear_messages(notebook_id)


# Notes


@api.post("/notebooks/{notebook_id}/notes", status_code=201)
async def write_note(app: App, notebook_id: str, body: NoteBody) -> dict[str, Any]:
    app.store.get_notebook(notebook_id)
    return app.studio.start_note(notebook_id, body.kind, body.title, body.source_ids, body.language)


@api.post("/notebooks/{notebook_id}/notes/saved", status_code=201)
async def save_answer(app: App, notebook_id: str, body: SavedNoteBody) -> dict[str, Any]:
    message = app.store.get_message(body.message_id)
    return app.store.add_note(
        notebook_id,
        "answer",
        body.title,
        content=message["content"],
        citations=message["citations"],
    )


@api.delete("/notes/{note_id}", status_code=204)
async def delete_note(app: App, note_id: str) -> None:
    app.studio.cancel(note_id)
    app.store.delete_note(note_id)


@api.api_route("/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
async def unknown_route(path: str) -> None:
    raise AppError("not_found", "No such endpoint", 404)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()

    services = Services(settings)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        services.start()
        yield
        await services.stop()

    app = FastAPI(title="ChatDoc+", version=__version__, lifespan=lifespan, docs_url=None)
    app.state.services = services
    app.add_middleware(LocalOnly, allowed_hosts=settings.allowed_hosts)

    @app.exception_handler(AppError)
    async def app_error(_: Request, exc: AppError) -> JSONResponse:
        return JSONResponse({"code": exc.code, "message": exc.message}, exc.status)

    app.include_router(api)

    if (WEB_DIR / "index.html").exists():
        app.mount("/assets", StaticFiles(directory=WEB_DIR / "assets"))

        @app.get("/{path:path}", include_in_schema=False)
        async def interface(path: str) -> FileResponse:
            icon = path == "favicon.svg"
            return FileResponse(
                WEB_DIR / ("favicon.svg" if icon else "index.html"),
                headers={"Cache-Control": "no-cache"},
            )

    return app
