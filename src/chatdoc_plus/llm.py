"""Everything that talks to the model servers: which models exist, chat models, embeddings."""

import re
from dataclasses import dataclass, field
from typing import Any

import httpx
from openai import APIConnectionError, APIStatusError, APITimeoutError, AsyncOpenAI
from pydantic import SecretStr
from pydantic_ai.exceptions import ModelAPIError, ModelHTTPError
from pydantic_ai.models import Model
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.ollama import OllamaProvider
from pydantic_ai.providers.openai_compatible import OpenAICompatibleProvider

from .errors import AppError
from .settings import Settings
from .store import Store

# Context windows assumed when the server doesn't say. Ollama's default can be as low as 4096,
# and it cuts longer prompts without an error.
OLLAMA_CONTEXT = 4096
OTHER_CONTEXT = 16384
MAX_CONTEXT = 32768  # more would mostly make local models slower

_EMBEDDING_NAMES = re.compile(
    r"embed|bge-|(^|/)e5-|gte-|minilm|rerank|paraphrase|whisper|tts", re.I
)

# Prefixes that some embedding models were trained with: (documents, queries).
_EMBEDDING_PREFIXES = {
    "nomic-embed-text": ("search_document: ", "search_query: "),
    "embeddinggemma": ("title: none | text: ", "task: search result | query: "),
    "mxbai-embed-large": ("", "Represent this sentence for searching relevant passages: "),
    "qwen3-embedding": (
        "",
        "Instruct: Given a question, retrieve passages that answer it\nQuery: ",
    ),
}


@dataclass
class ServerInfo:
    reachable: bool = False
    is_ollama: bool = False
    models: list[str] = field(default_factory=list)
    context_sizes: dict[str, int] = field(default_factory=dict)  # as reported by vLLM
    error: str | None = None


def _same_model(a: str, b: str) -> bool:
    """Ollama lists `bge-m3:latest` for a model everyone calls `bge-m3`."""
    return a.removesuffix(":latest") == b.removesuffix(":latest")


def explain(exc: BaseException) -> AppError:
    """Turn an error from a model server into something the user can act on."""
    if isinstance(exc, AppError):
        return exc
    status = exc.status_code if isinstance(exc, (APIStatusError, ModelHTTPError)) else None
    if status in (401, 403):
        return AppError("llm_auth", "The model server refused the API key", 502)
    if status == 404:
        return AppError("model_missing", f"The server doesn't have this model: {exc}", 502)
    if status is not None:
        return AppError("llm_error", f"The model server answered with an error: {exc}", 502)
    if isinstance(exc, (APITimeoutError, httpx.TimeoutException)):
        return AppError("llm_timeout", "The model took too long to answer", 504)
    if isinstance(exc, (APIConnectionError, httpx.HTTPError, ModelAPIError)):
        return AppError("llm_unreachable", "The model server can't be reached", 502)
    return AppError("internal", f"{type(exc).__name__}: {exc}", 500)


class LLM:
    def __init__(self, settings: Settings, store: Store):
        self.settings = settings
        self._store = store
        self._chat = self._client(settings.llm_base_url, settings.llm_api_key)
        self._embeddings = self._client(settings.embedding_url, settings.embedding_key)
        self._http = httpx.AsyncClient(timeout=5)

    def _client(self, base_url: str, key: SecretStr | None) -> AsyncOpenAI:
        return AsyncOpenAI(
            base_url=base_url,
            api_key=key.get_secret_value() if key else "not-needed",
            timeout=self.settings.request_timeout,
            max_retries=1,
        )

    async def close(self) -> None:
        await self._http.aclose()
        await self._chat.close()
        await self._embeddings.close()

    # Discovery

    async def server_info(self, *, embeddings: bool = False) -> ServerInfo:
        client = self._embeddings if embeddings else self._chat
        root = str(client.base_url).rstrip("/").removesuffix("/v1")
        info = ServerInfo()
        try:
            async for model in client.with_options(timeout=5, max_retries=0).models.list():
                info.models.append(model.id)
                if isinstance(size := getattr(model, "max_model_len", None), int):
                    info.context_sizes[model.id] = size
            info.reachable = True
        except Exception as exc:
            info.error = explain(exc).code
            return info
        try:
            response = await self._http.get(f"{root}/api/version")
            info.is_ollama = response.is_success and "version" in response.json()
        except (httpx.HTTPError, ValueError, TypeError):
            pass
        return info

    def pick_chat_model(self, info: ServerInfo) -> str | None:
        chosen = self._store.get_preference("chat_model")
        candidates = [m for m in info.models if not _EMBEDDING_NAMES.search(m)]
        if chosen and (chosen in info.models or not info.models):
            return chosen
        return self.settings.llm_model or (candidates[0] if candidates else None)

    @staticmethod
    def chat_models(info: ServerInfo) -> list[str]:
        return sorted(m for m in info.models if not _EMBEDDING_NAMES.search(m))

    @staticmethod
    def has_model(info: ServerInfo, name: str) -> bool:
        return any(_same_model(name, m) for m in info.models)

    async def _ollama(self, method: str, path: str, **kwargs: Any) -> dict[str, Any]:
        root = str(self._chat.base_url).rstrip("/").removesuffix("/v1")
        try:
            response = await self._http.request(method, f"{root}{path}", **kwargs)
            data = response.json() if response.is_success else {}
        except (httpx.HTTPError, ValueError):
            return {}
        return data if isinstance(data, dict) else {}

    async def supports_tools(self, info: ServerInfo, name: str) -> bool | None:
        """None when the server doesn't say."""
        if not info.is_ollama:
            return None
        data = await self._ollama("POST", "/api/show", json={"model": name})
        capabilities = data.get("capabilities")
        return "tools" in capabilities if isinstance(capabilities, list) else None

    async def context_size(self, info: ServerInfo, name: str) -> tuple[int, bool]:
        """The context window to plan for, and whether the server confirmed it."""
        if self.settings.context_tokens:
            return self.settings.context_tokens, True
        size: Any = info.context_sizes.get(name)
        if info.is_ollama:
            loaded = (await self._ollama("GET", "/api/ps")).get("models") or []
            size = next(
                (m.get("context_length") for m in loaded if _same_model(m.get("name", ""), name)),
                None,
            )
        if isinstance(size, int) and size > 0:
            return min(size, MAX_CONTEXT), True
        return (OLLAMA_CONTEXT if info.is_ollama else OTHER_CONTEXT), False

    # Chat

    async def require_chat_model(self) -> tuple[ServerInfo, str]:
        info = await self.server_info()
        if not info.reachable:
            raise AppError(info.error or "llm_unreachable", "The model server can't be used", 502)
        name = self.pick_chat_model(info)
        if name is None:
            raise AppError("no_model", "The server has no chat model yet", 502)
        return info, name

    def chat_model(self, info: ServerInfo, name: str) -> Model:
        if info.is_ollama:
            return OpenAIChatModel(name, provider=OllamaProvider(openai_client=self._chat))
        return OpenAIChatModel(
            name, provider=OpenAICompatibleProvider("chatdoc", openai_client=self._chat)
        )

    # Embeddings

    def _prefixes(self) -> tuple[str, str]:
        name = self.settings.embed_model.rsplit("/", 1)[-1].lower().split(":")[0]
        for known, prefixes in _EMBEDDING_PREFIXES.items():
            # Also nomic-embed-text-v1.5 or Qwen3-Embedding-0.6B, but not a fine-tuned variant.
            if re.fullmatch(rf"{known}(-v[\d.]+\S*|-[\d.]+[bm])?", name):
                return prefixes
        return "", ""

    async def _embed(self, texts: list[str]) -> list[list[float]]:
        response = await self._embeddings.embeddings.create(
            model=self.settings.embed_model, input=texts, encoding_format="float"
        )
        return [item.embedding for item in sorted(response.data, key=lambda item: item.index)]

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        prefix, _ = self._prefixes()
        return await self._embed([prefix + text for text in texts])

    async def embed_query(self, text: str) -> list[float]:
        _, prefix = self._prefixes()
        return (await self._embed([prefix + text]))[0]
