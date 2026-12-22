"""Configuration. Every option has a default and can be set with a CHATDOC_* variable or a .env file."""

from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="CHATDOC_", env_file=".env", extra="ignore")

    # Chat model: any server that speaks the OpenAI API (Ollama, vLLM, LiteLLM, LM Studio, OpenAI...).
    llm_base_url: str = "http://localhost:11434/v1"
    llm_api_key: SecretStr | None = None
    llm_model: str | None = None  # None: the one picked in the app, else the first one available

    # Embedding model. The server defaults to the chat one.
    embed_base_url: str | None = None
    embed_api_key: SecretStr | None = None
    embed_model: str = "bge-m3"
    embed_batch_size: int = Field(default=16, ge=1)

    # Context window in tokens. None: ask the server, and stay careful when it doesn't say.
    context_tokens: int | None = Field(default=None, ge=2048)
    # Set to false for models that accept tools but misuse them: one search per question, no more.
    agentic: bool = True
    # Longest a model may stay silent, in seconds. Local models can be slow to load.
    request_timeout: float = 600

    # Storage. Qdrant runs inside the app unless a server URL is given.
    data_dir: Path = Path.home() / ".chatdoc-plus"
    qdrant_url: str | None = None
    qdrant_api_key: SecretStr | None = None

    max_upload_mb: int = 200

    # Web server. There is no login: keep it on this machine, or put an authenticating proxy in front.
    host: str = "127.0.0.1"
    port: int = 8501
    allowed_hosts: list[str] = ["localhost", "127.0.0.1", "[::1]"]

    @property
    def embedding_url(self) -> str:
        return self.embed_base_url or self.llm_base_url

    @property
    def embedding_key(self) -> SecretStr | None:
        # Never send the chat server's key to a different embedding server.
        if self.embed_api_key or self.embed_base_url:
            return self.embed_api_key
        return self.llm_api_key
