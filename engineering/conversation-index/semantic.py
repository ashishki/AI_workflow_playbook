"""Local multilingual embeddings and exact vector ranking, stored in ordinary SQLite.

The vector table is deliberately a *derived index*. No extension, daemon,
additional server. Remote adapters are explicit and opt-in. Large collections may require a
future measured ANN implementation; semantic recall is not limited by FTS.
"""
from __future__ import annotations

import math
from pathlib import Path
import struct

MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
DIM = 384
MODEL_KEY = "fastembed:paraphrase-multilingual-MiniLM-L12-v2:384"


class Unavailable(RuntimeError):
    pass


class LocalEmbedding:
    def __init__(self, cache_dir: Path, *, allow_download: bool = False):
        try:
            from fastembed import TextEmbedding
        except ImportError as exc:
            raise Unavailable("Install the optional fastembed dependency first") from exc
        try:
            self.model = TextEmbedding(model_name=MODEL,
                                       cache_dir=str(cache_dir.expanduser()),
                                       local_files_only=not allow_download,
                                       threads=2)
        except Exception as exc:
            raise Unavailable(
                "Local multilingual model missing or unusable; explicit download is required"
            ) from exc

    model_key = MODEL_KEY
    dimensions = DIM
    remote = False

    def encode(self, texts: list[str]) -> list[list[float]]:
        return [list(map(float, vector)) for vector in self.model.embed(texts, batch_size=16)]


def pack(vec: list[float], dimensions: int = DIM) -> bytes:
    if not 1 <= dimensions <= 3072 or len(vec) != dimensions or not all(math.isfinite(x) for x in vec):
        raise ValueError("Invalid embedding dimensions or non-finite value")
    norm = math.sqrt(sum(x*x for x in vec))
    if norm <= 0:
        raise ValueError("Zero embedding")
    return struct.pack(f"<{dimensions}f", *(x/norm for x in vec))


def unpack(blob: bytes, dimensions: int = DIM) -> tuple[float, ...]:
    if len(blob) != dimensions * 4:
        raise ValueError("Invalid persisted vector")
    return struct.unpack(f"<{dimensions}f", blob)


def chunk_spans(text: str, *, size: int = 900, overlap: int = 180) -> list[tuple[int,str]]:
    """Bounded overlapping evidence spans, including interior text."""
    if not 200 <= size <= 3000 or not 0 <= overlap < size:
        raise ValueError("Invalid chunk boundaries")
    spans=[]
    for start in range(0,len(text),size-overlap):
        spans.append((start,text[start:start+size]))
        if start+size>=len(text):
            break
    return spans


def embed_missing(db, encoder, *, max_messages: int = 200, batch_size: int = 16,
                  project: str | None = None, exclude_projects: tuple[str, ...] = (),
                  plan_only: bool = False) -> dict:
    """Commit all chunks of each message atomically; safe to resume after crash."""
    if max_messages < 1 or max_messages > 20000 or not 1 <= batch_size <= 128:
        raise ValueError("Unbounded embedding request")
    model_key = getattr(encoder, "model_key", MODEL_KEY)
    dimensions = getattr(encoder, "dimensions", DIM)
    sql = """
        SELECT m.id,m.text,m.text_hash FROM messages AS m
        JOIN sessions s ON s.provider=m.provider AND s.sid=m.sid
        LEFT JOIN vectors AS v ON m.id=v.message_id AND v.chunk_index=0
        WHERE (v.message_id IS NULL OR v.model!=? OR v.text_hash!=m.text_hash)
    """
    values: list = [model_key]
    if project:
        sql += " AND project_contains(s.project, ?)"
        values.append(project)
    for excluded in exclude_projects:
        if excluded:
            sql += " AND NOT project_contains(s.project, ?)"
            values.append(excluded)
    sql += " ORDER BY m.id LIMIT ?"
    values.append(max_messages)
    rows = db.execute(sql, values).fetchall()
    if plan_only:
        return {"status":"plan_only","provider_model_key":model_key,
                "messages":len(rows),
                "chunks":sum(len(chunk_spans(r["text"])) for r in rows),
                "characters":sum(len(chunk) for r in rows for _,chunk in chunk_spans(r["text"])),
                "network_requests":0,
                "warning":"Characters are not tokens or a price estimate."}
    total = 0
    chunks_total = 0
    for row in rows:
        spans=chunk_spans(row["text"])
        vectors=[]
        for start in range(0,len(spans),batch_size):
            block=spans[start:start+batch_size]
            texts=[text for _,text in block]
            encoded=(encoder.encode_document(texts) if hasattr(encoder, "encode_document")
                     else encoder.encode(texts))
            if len(encoded)!=len(block):
                raise ValueError("Embedding model returned mismatched count")
            vectors.extend(encoded)
        if len(vectors)!=len(spans):
            raise ValueError("Incomplete embedding result")
        db.execute("BEGIN IMMEDIATE")
        try:
            current = db.execute("SELECT text_hash FROM messages WHERE id=?", (row["id"],)).fetchone()
            if not current or current["text_hash"] != row["text_hash"]:
                db.rollback()
                continue
            db.execute("DELETE FROM vectors WHERE message_id=?",(row["id"],))
            for idx,((offset,_),vector) in enumerate(zip(spans,vectors)):
                db.execute("""
                    INSERT INTO vectors(message_id,chunk_index,chunk_start,model,text_hash,embedding)
                    VALUES(?,?,?,?,?,?)
                """,(row["id"],idx,offset,model_key,row["text_hash"],pack(vector,dimensions)))
            db.commit()
        except BaseException:
            db.rollback()
            raise
        total += 1
        chunks_total += len(spans)
    return {"embedded_messages":total,"embedded_chunks":chunks_total,
            "model":model_key,"pending":db.execute("""
        SELECT count(*) FROM messages m LEFT JOIN vectors v
        ON m.id=v.message_id AND v.chunk_index=0
        WHERE v.message_id IS NULL OR v.model!=? OR v.text_hash!=m.text_hash
    """,(model_key,)).fetchone()[0]}


def cosine(blob: bytes, query: tuple[float,...]) -> float:
    data = unpack(blob,len(query))
    # Stored vectors and query are already unit-normalized.
    return sum(a*b for a,b in zip(data,query))


def nearest(db, query: str, encoder, *, provider: str | None = None,
            project: str | None = None, since: str | None = None,
            until: str | None = None, limit: int = 80) -> list[tuple[int,float,int]]:
    model_key = getattr(encoder, "model_key", MODEL_KEY)
    dimensions = getattr(encoder, "dimensions", DIM)
    sql = """
        SELECT m.id, v.embedding, v.chunk_start FROM vectors v
        JOIN messages m ON m.id=v.message_id
        JOIN sessions s ON s.provider=m.provider AND s.sid=m.sid
        WHERE v.model=? AND v.text_hash=m.text_hash
    """
    params: list = [model_key]
    if provider:
        sql += " AND m.provider=?"
        params.append(provider)
    if project:
        sql += " AND project_contains(s.project, ?)"
        params.append(project)
    if since:
        sql += " AND m.timestamp>=?"
        params.append(since)
    if until:
        sql += " AND m.timestamp<?"
        params.append(until)
    # Scope-aware preflight BEFORE sending a paid/private search query.
    # Vector data from another project does not authorize egress here.
    sql_preflight = sql.replace("SELECT m.id, v.embedding, v.chunk_start", "SELECT 1")
    if not db.execute(sql_preflight + " LIMIT 1",params).fetchone():
        return []
    query_vectors=(encoder.encode_query([query]) if hasattr(encoder, "encode_query")
                   else encoder.encode([query]))
    vector = unpack(pack(query_vectors[0],dimensions),dimensions)
    # Exact cosine across ALL stored chunks, not only FTS candidates.
    # Keep best chunk for each message; return bounded distinct messages.
    import heapq
    best: dict[int,tuple[float,int]] = {}
    for row in db.execute(sql,params):
        score = cosine(row["embedding"],vector)
        mid=row["id"]
        if mid not in best or score > best[mid][0]:
            best[mid]=(score,row["chunk_start"])
    top=heapq.nlargest(limit,((score,mid,start) for mid,(score,start) in best.items()))
    return [(mid,score,start) for score,mid,start in top]
