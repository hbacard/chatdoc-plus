"""The vector index: hybrid search (meaning + keywords) in Qdrant."""

import hashlib
import re
from collections.abc import Sequence
from pathlib import Path

from qdrant_client import AsyncQdrantClient, models

from .errors import AppError
from .settings import Settings
from .sparse import document_vector, query_vector

DENSE = "dense"
SPARSE = "keywords"


def index_key(settings: Settings) -> str:
    """One collection per embedding model: vectors from two models can't be compared."""
    name = settings.embed_model.removesuffix(":latest")
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:40]
    return f"chatdoc-{slug}-{hashlib.sha256(name.encode()).hexdigest()[:8]}"


def _only(source_ids: Sequence[str]) -> models.Filter:
    condition = models.FieldCondition(key="source_id", match=models.MatchAny(any=list(source_ids)))
    return models.Filter(must=[condition])


class VectorIndex:
    def __init__(self, settings: Settings):
        self.key = index_key(settings)
        if settings.qdrant_url:
            key = settings.qdrant_api_key
            self._client = AsyncQdrantClient(
                url=settings.qdrant_url,
                api_key=key.get_secret_value() if key else None,
                timeout=60,
            )
        else:
            path: Path = settings.data_dir / "qdrant"
            try:
                self._client = AsyncQdrantClient(path=str(path))
            except RuntimeError as exc:
                if "already accessed" not in str(exc):
                    raise
                raise AppError(
                    "already_running", f"ChatDoc+ is already running on {settings.data_dir}"
                ) from exc

    async def close(self) -> None:
        await self._client.close()

    async def _ensure_collection(self, size: int) -> None:
        if await self._client.collection_exists(self.key):
            return
        await self._client.create_collection(
            self.key,
            vectors_config={DENSE: models.VectorParams(size=size, distance=models.Distance.COSINE)},
            sparse_vectors_config={SPARSE: models.SparseVectorParams(modifier=models.Modifier.IDF)},
        )
        if not self._client_is_local:
            await self._client.create_payload_index(
                self.key, "source_id", models.PayloadSchemaType.KEYWORD
            )

    @property
    def _client_is_local(self) -> bool:
        return self._client.init_options.get("path") is not None

    async def add(
        self, source_id: str, ids: Sequence[str], texts: Sequence[str], dense: list[list[float]]
    ) -> None:
        await self._ensure_collection(len(dense[0]))
        await self._client.upsert(
            self.key,
            points=[
                models.PointStruct(
                    id=chunk_id,
                    vector={DENSE: vector, SPARSE: document_vector(text)},
                    payload={"source_id": source_id},
                )
                for chunk_id, text, vector in zip(ids, texts, dense, strict=True)
            ],
        )

    async def delete_sources(self, source_ids: Sequence[str]) -> None:
        """Remove these sources from every collection, old embedding models included."""
        if not source_ids:
            return
        for collection in (await self._client.get_collections()).collections:
            if collection.name.startswith("chatdoc-"):
                await self._client.delete(
                    collection.name, models.FilterSelector(filter=_only(source_ids))
                )

    async def search(
        self, text: str, vector: list[float], source_ids: Sequence[str], limit: int
    ) -> list[str]:
        """Ids of the best passages. The two rankings are merged with reciprocal rank fusion."""
        if not source_ids or not await self._client.collection_exists(self.key):
            return []
        only = _only(source_ids)
        depth = max(limit * 4, 20)
        prefetch = [models.Prefetch(query=vector, using=DENSE, filter=only, limit=depth)]
        keywords = query_vector(text)
        if keywords.indices:
            prefetch.append(models.Prefetch(query=keywords, using=SPARSE, filter=only, limit=depth))
        result = await self._client.query_points(
            self.key,
            prefetch=prefetch,
            query=models.FusionQuery(fusion=models.Fusion.RRF),
            limit=limit,
            with_payload=False,
        )
        return [str(point.id) for point in result.points]
