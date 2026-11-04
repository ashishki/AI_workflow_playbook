"""Explicit opt-in external embeddings: fixed vendor endpoints, bounded egress.

Nothing in this module runs a network request during import or construction.
The caller must authorize both the remote provider and each embed/search action.
Payloads, keys, embeddings and raw provider errors are never logged.
"""
from __future__ import annotations

import json
import math
import os
from typing import Callable
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

class RemoteEmbeddingError(RuntimeError):
    """Sanitized error. Never include upstream bodies or request payloads."""


# Only documented text embedding families, with supported output dimensions.
SPECS = {
    "openai": {
        "default": ("text-embedding-3-small", 384),
        "models": {
            "text-embedding-3-small": (384, 768, 1536),
            "text-embedding-3-large": (384, 768, 1536, 3072),
        },
        "env": "OPENAI_API_KEY",
        "url": "https://api.openai.com/v1/embeddings",
    },
    "voyage": {
        "default": ("voyage-4-lite", 512),
        "models": {
            "voyage-4-lite": (256, 512, 1024, 2048),
            "voyage-4": (256, 512, 1024, 2048),
            "voyage-4-large": (256, 512, 1024, 2048),
        },
        "env": "VOYAGE_API_KEY",
        "url": "https://api.voyageai.com/v1/embeddings",
    },
    "gemini": {
        "default": ("gemini-embedding-001", 768),
        "models": {
            "gemini-embedding-001": (384, 768, 1536, 3072),
            "gemini-embedding-2": (384, 768, 1536, 3072),
        },
        "env": "GEMINI_API_KEY",
        "url": "https://generativelanguage.googleapis.com/v1beta/models/",
    },
}
MAX_RESPONSE_BYTES = 12 * 1024 * 1024


def vendor_models() -> dict:
    return {provider: {"default": entry["default"],
                       "models": entry["models"],
                       "credential_env": entry["env"]}
            for provider, entry in SPECS.items()}



def configuration(provider: str, model: str | None = None,
                  dimensions: int | None = None) -> tuple[str,int,str]:
    """Resolve a stable embedding identity without credentials or network."""
    if provider == "local":
        if model not in (None, "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2") or dimensions not in (None,384):
            raise ValueError("Local model and dimensions are fixed in this version")
        return ("sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
                384,"fastembed:paraphrase-multilingual-MiniLM-L12-v2:384")
    if provider not in SPECS:
        raise ValueError("Unknown embedding provider")
    spec = SPECS[provider]
    default_model, default_dim = spec["default"]
    chosen_model = model or default_model
    chosen_dim = dimensions if dimensions is not None else default_dim
    if chosen_model not in spec["models"] or chosen_dim not in spec["models"][chosen_model]:
        raise ValueError("Unsupported model/dimensions for this embedding provider")
    return chosen_model,chosen_dim,f"{provider}:{chosen_model}:{chosen_dim}:retrieval-v1"


def _post(request: Request, timeout: int) -> dict:
    try:
        with urlopen(request, timeout=timeout) as response:
            raw = response.read(MAX_RESPONSE_BYTES + 1)
        if len(raw) > MAX_RESPONSE_BYTES:
            raise RemoteEmbeddingError("Embedding response exceeded the size limit")
        document = json.loads(raw.decode("utf-8"))
        if not isinstance(document, dict):
            raise RemoteEmbeddingError("Malformed embedding response")
        return document
    except HTTPError as exc:
        # Error response bodies may echo request content or credential details.
        raise RemoteEmbeddingError(f"Embedding provider returned HTTP {exc.code}") from None
    except (URLError, TimeoutError):
        raise RemoteEmbeddingError("Embedding provider unavailable or timed out") from None
    except (ValueError, UnicodeError):
        raise RemoteEmbeddingError("Malformed embedding provider response") from None


class RemoteEmbedding:
    remote = True

    def __init__(self, provider: str, *, model: str | None = None,
                 dimensions: int | None = None,
                 allow_remote: bool = False,
                 max_requests: int = 0, max_characters: int = 0,
                 timeout: int = 25, transport: Callable | None = None,
                 key: str | None = None):
        if provider not in SPECS:
            raise ValueError("Unknown embedding provider")
        spec = SPECS[provider]
        self.provider = provider
        self.model, self.dimensions, self.model_key = configuration(provider,model,dimensions)
        if not allow_remote:
            raise RemoteEmbeddingError("Remote embeddings require explicit --allow-remote")
        if not (1 <= max_requests <= 10000 and 1 <= max_characters <= 20_000_000):
            raise RemoteEmbeddingError("Remote calls require bounded requests and text characters")
        if not 1 <= timeout <= 120:
            raise ValueError("Invalid embedding timeout")
        self.key = key if key is not None else os.environ.get(spec["env"], "")
        if not self.key:
            raise RemoteEmbeddingError(f"Missing {spec['env']} in environment")
        self.remaining_requests = max_requests
        self.remaining_characters = max_characters
        self.sent_requests = 0
        self.sent_characters = 0
        self.provider_tokens_observed = 0
        self.tokens_usage_complete = True
        self.timeout = timeout
        self._transport = transport or _post

    def encode_document(self, texts: list[str]) -> list[list[float]]:
        return self._encode(texts, "document")

    def encode_query(self, texts: list[str]) -> list[list[float]]:
        return self._encode(texts, "query")

    def _charge(self, texts: list[str]) -> None:
        if not texts or any(not isinstance(t, str) or not t.strip() for t in texts):
            raise RemoteEmbeddingError("Embedding input cannot be blank")
        size = sum(len(t) for t in texts)
        if self.remaining_requests < 1 or self.remaining_characters < size:
            raise RemoteEmbeddingError("Explicit remote request/character budget exhausted")
        # Count attempted requests, including provider failures and retries.
        self.remaining_requests -= 1
        self.remaining_characters -= size
        self.sent_requests += 1
        self.sent_characters += size

    def _request(self, payload: dict, *, task: str) -> dict:
        spec = SPECS[self.provider]
        url = spec["url"]
        if self.provider == "gemini":
            url += f"{self.model}:embedContent"
            headers = {"Content-Type": "application/json", "x-goog-api-key": self.key}
        else:
            headers = {"Content-Type": "application/json", "Authorization": f"Bearer {self.key}"}
        request = Request(url, data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                          headers=headers, method="POST")
        try:
            response = self._transport(request, self.timeout)
        except RemoteEmbeddingError:
            raise
        except Exception:
            raise RemoteEmbeddingError("Embedding transport failed") from None
        if not isinstance(response, dict):
            raise RemoteEmbeddingError("Malformed embedding response")
        usage = response.get("usage")
        tokens = usage.get("total_tokens") if isinstance(usage, dict) else None
        if isinstance(tokens, int) and not isinstance(tokens, bool) and tokens >= 0:
            self.provider_tokens_observed += tokens
        else:
            self.tokens_usage_complete = False
        return response

    def _validate(self, vectors: object, expected: int) -> list[list[float]]:
        if not isinstance(vectors, list) or len(vectors) != expected:
            raise RemoteEmbeddingError("Unexpected embedding count")
        for vector in vectors:
            if (not isinstance(vector, list) or len(vector) != self.dimensions
                    or not all(isinstance(x, (int, float)) and not isinstance(x, bool)
                               and math.isfinite(x) for x in vector)):
                raise RemoteEmbeddingError("Invalid embedding dimensions or values")
        return vectors

    def _encode(self, texts: list[str], task: str) -> list[list[float]]:
        if not texts:
            return []
        if self.provider == "openai":
            self._charge(texts)
            response = self._request({
                "input": texts, "model": self.model,
                "dimensions": self.dimensions, "encoding_format": "float"
            }, task=task)
            data = response.get("data")
            if not isinstance(data, list) or len(data) != len(texts):
                raise RemoteEmbeddingError("Unexpected embedding count")
            # OpenAI returns an index for each embedding. Validate exact order.
            indexed = {}
            for item in data:
                if (not isinstance(item, dict) or not isinstance(item.get("index"), int)
                        or item["index"] in indexed or item["index"] < 0
                        or item["index"] >= len(texts)):
                    raise RemoteEmbeddingError("Invalid embedding index")
                indexed[item["index"]] = item.get("embedding")
            return self._validate([indexed.get(i) for i in range(len(texts))], len(texts))
        if self.provider == "voyage":
            self._charge(texts)
            response = self._request({
                "input": texts, "model": self.model, "input_type": task,
                "output_dimension": self.dimensions, "output_dtype": "float",
                "truncation": False
            }, task=task)
            data = response.get("data")
            if not isinstance(data, list) or len(data) != len(texts):
                raise RemoteEmbeddingError("Unexpected embedding count")
            indexed = {}
            for item in data:
                if (not isinstance(item, dict) or not isinstance(item.get("index"), int)
                        or item["index"] in indexed or item["index"] < 0
                        or item["index"] >= len(texts)):
                    raise RemoteEmbeddingError("Invalid embedding index")
                indexed[item["index"]] = item.get("embedding")
            return self._validate([indexed.get(i) for i in range(len(texts))], len(texts))
        vectors = []
        for text in texts:
            # Gemini's embedContent method handles one text per call.
            # gemini-embedding-001 uses retrieval-specific taskType.
            # gemini-embedding-2 uses the provider's documented text instructions.
            if self.model == "gemini-embedding-2":
                prepared = (
                    "task: search result | query: " if task == "query"
                    else "title: none | text: "
                ) + text
                config = {"output_dimensionality": self.dimensions}
            else:
                prepared = text
                config = {"output_dimensionality": self.dimensions,
                          "task_type": "RETRIEVAL_QUERY" if task == "query"
                          else "RETRIEVAL_DOCUMENT"}
            self._charge([prepared])
            response = self._request({
                "content": {"parts": [{"text": prepared}]},
                "embedContentConfig": config
            }, task=task)
            embedding = response.get("embedding")
            vectors.append(embedding.get("values") if isinstance(embedding, dict) else None)
        return self._validate(vectors, len(texts))

    def usage_summary(self) -> dict:
        return {"provider": self.provider, "model": self.model,
                "dimensions": self.dimensions, "requests_attempted": self.sent_requests,
                "characters_sent": self.sent_characters,
                "usage_tokens_observed": self.provider_tokens_observed if self.tokens_usage_complete else None,
                "usage_complete": self.tokens_usage_complete,
                "billing": "Provider billing must be verified separately; no USD amount inferred."}
