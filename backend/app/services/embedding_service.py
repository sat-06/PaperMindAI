"""Low-memory quantized ONNX embedding service (all-MiniLM-L6-v2, 384-d)."""

from __future__ import annotations

import asyncio
import gc
import logging
import threading
from typing import TYPE_CHECKING

from fastapi import HTTPException, status

from app.core.config import get_settings
from app.utils.memory_monitor import memory_monitor

if TYPE_CHECKING:
    import numpy as np
    import onnxruntime as ort
    from tokenizers import Tokenizer

logger = logging.getLogger(__name__)


class EmbeddingService:
    """Lazy singleton embedding generator using quantized ONNX Runtime or remote HTTP."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._session: ort.InferenceSession | None = None
        self._tokenizer: Tokenizer | None = None
        self._input_names: set[str] = set()

    @property
    def is_loaded(self) -> bool:
        return self._session is not None and self._tokenizer is not None

    def _load_onnx_model(self) -> None:
        if self._session is not None and self._tokenizer is not None:
            return

        with self._lock:
            if self._session is not None and self._tokenizer is not None:
                return

            settings = get_settings()
            model_dir = settings.resolved_embedding_model_dir
            model_path = model_dir / "model_quantized.onnx"
            if not model_path.exists():
                fallback_path = model_dir / "model.onnx"
                if fallback_path.exists():
                    model_path = fallback_path
                else:
                    raise HTTPException(
                        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                        detail=(
                            f"ONNX embedding model not found in {model_dir}. "
                            "Run scripts/download_onnx_model.py during build."
                        ),
                    )

            tokenizer_path = model_dir / "tokenizer.json"
            if not tokenizer_path.exists():
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail=f"Tokenizer JSON not found in {model_dir}.",
                )

            with memory_monitor.track("embedding"):
                import onnxruntime as ort
                from tokenizers import Tokenizer

                tokenizer = Tokenizer.from_file(str(tokenizer_path))
                tokenizer.enable_truncation(max_length=settings.EMBEDDING_MAX_LENGTH)
                tokenizer.enable_padding(pad_id=0, pad_token="[PAD]")

                opts = ort.SessionOptions()
                # Strict thread & memory arena caps for Render Free 512 MB limit
                opts.intra_op_num_threads = 1
                opts.inter_op_num_threads = 1
                opts.enable_mem_pattern = False
                opts.enable_cpu_mem_arena = False
                opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_BASIC

                session = ort.InferenceSession(
                    str(model_path),
                    sess_options=opts,
                    providers=["CPUExecutionProvider"],
                )

                self._input_names = {inp.name for inp in session.get_inputs()}
                self._tokenizer = tokenizer
                self._session = session
                logger.info(
                    "Loaded ONNX embedding model from %s (RSS=%.2f MB)",
                    model_path,
                    memory_monitor.current_rss_mb(),
                )

    def _embed_batch_onnx(self, texts: list[str]) -> np.ndarray:
        import numpy as np

        self._load_onnx_model()
        assert self._tokenizer is not None and self._session is not None

        encodings = self._tokenizer.encode_batch(texts)
        input_ids = np.array([enc.ids for enc in encodings], dtype=np.int64)
        attention_mask = np.array([enc.attention_mask for enc in encodings], dtype=np.int64)

        feeds: dict[str, np.ndarray] = {
            "input_ids": input_ids,
            "attention_mask": attention_mask,
        }
        if "token_type_ids" in self._input_names:
            feeds["token_type_ids"] = np.zeros_like(input_ids, dtype=np.int64)

        token_embeddings = self._session.run(None, feeds)[0]
        mask_expanded = attention_mask[:, :, None].astype(np.float32)
        summed = np.sum(token_embeddings * mask_expanded, axis=1)
        counts = np.clip(np.sum(mask_expanded, axis=1), a_min=1e-9, a_max=None)
        pooled = summed / counts

        norms = np.linalg.norm(pooled, axis=1, keepdims=True)
        normalized = (pooled / np.clip(norms, a_min=1e-12, a_max=None)).astype(np.float32)
        del encodings, input_ids, attention_mask, feeds, token_embeddings, mask_expanded, summed, counts, pooled, norms
        return normalized

    def embed_texts_sync(self, texts: list[str]) -> np.ndarray:
        """Synchronously encode texts in bounded batches into L2-normalized float32 vectors."""
        import numpy as np

        settings = get_settings()
        if not texts:
            return np.zeros((0, settings.EMBEDDING_DIM), dtype=np.float32)

        memory_monitor.check_memory_budget("embedding_inference")
        batch_size = settings.EMBEDDING_BATCH_SIZE
        result = np.empty((len(texts), settings.EMBEDDING_DIM), dtype=np.float32)

        with memory_monitor.track("embedding"):
            for i in range(0, len(texts), batch_size):
                batch = texts[i : i + batch_size]
                vec = self._embed_batch_onnx(batch)
                if vec.shape[1] != settings.EMBEDDING_DIM:
                    raise RuntimeError(
                        f"Unexpected embedding dimension {vec.shape[1]} != {settings.EMBEDDING_DIM}"
                    )
                result[i : i + len(batch)] = vec
                del vec

        if len(texts) > batch_size:
            gc.collect()
        return result

    async def _embed_remote(self, texts: list[str]) -> np.ndarray:
        import httpx
        import numpy as np

        settings = get_settings()
        if not settings.REMOTE_EMBEDDING_URL:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="REMOTE_EMBEDDING_URL is not configured.",
            )
        headers = {}
        if settings.REMOTE_EMBEDDING_API_KEY:
            headers["Authorization"] = f"Bearer {settings.REMOTE_EMBEDDING_API_KEY}"

        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(
                settings.REMOTE_EMBEDDING_URL,
                json={"input": texts},
                headers=headers,
            )
            resp.raise_for_status()
            data = resp.json()
            vectors = np.array(data["embeddings"], dtype=np.float32)
            norms = np.linalg.norm(vectors, axis=1, keepdims=True)
            return (vectors / np.clip(norms, a_min=1e-12, a_max=None)).astype(np.float32)

    async def embed_texts(self, texts: list[str]) -> np.ndarray:
        """Async wrapper for bounded embedding inference."""
        settings = get_settings()
        if settings.EMBEDDING_PROVIDER == "remote" or not settings.USE_ONNX:
            return await self._embed_remote(texts)
        return await asyncio.to_thread(self.embed_texts_sync, texts)

    async def embed_query(self, query: str) -> np.ndarray:
        """Encode a single search query into a 1D normalized float32 vector."""
        vecs = await self.embed_texts([query])
        return vecs[0]

    def unload(self) -> None:
        """Release ONNX session and tokenizer to reclaim memory."""
        with self._lock:
            self._session = None
            self._tokenizer = None
            self._input_names = set()
            gc.collect()


embedding_service = EmbeddingService()
