#!/usr/bin/env python3
"""Local conversation index with optional explicitly authorized embedding APIs."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import sqlite3
import sys

from store import DB_DEFAULT, forget, ingest, open_db, scan, sources_from_home, status
from semantic import LocalEmbedding, Unavailable, MODEL_KEY, embed_missing, nearest
from providers import SPECS, RemoteEmbedding, RemoteEmbeddingError, configuration, vendor_models

CACHE = Path.home() / ".cache" / "playbook" / "conversation-index-model"


def source_specs(values: list[str]) -> list[tuple[str,Path]]:
    if not values:
        return sources_from_home()
    result = []
    for value in values:
        provider, sep, path = value.partition(":")
        if not sep or provider not in {"codex","claude"} or not path:
            raise ValueError("Source must be codex:/path or claude:/path")
        result.append((provider,Path(path).expanduser()))
    return result


def safe_fts(query: str) -> str:
    tokens = re.findall(r"[^\W_]+", query, flags=re.UNICODE)[:14]
    return " OR ".join('"' + word.replace('"','') + '"*' for word in tokens if word)


def lexical(db, query: str, *, provider: str | None,
            project: str | None, since: str | None,
            until: str | None, limit: int) -> list[tuple[int,float]]:
    expression = safe_fts(query)
    if not expression:
        return []
    sql = """
        SELECT m.id, bm25(messages_fts) AS score
        FROM messages_fts JOIN messages m ON m.id=messages_fts.rowid
        JOIN sessions s ON m.provider=s.provider AND m.sid=s.sid
        WHERE messages_fts MATCH ?
    """
    params: list = [expression]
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
    sql += " ORDER BY score LIMIT ?"
    params.append(limit)
    return [(r["id"],-float(r["score"])) for r in db.execute(sql,params)]


def search(db, query: str, *, mode: str = "hybrid", provider: str | None = None,
           project: str | None = None, since: str | None = None,
           until: str | None = None, limit: int = 10, encoder=None) -> dict:
    if not query.strip() or not 1 <= limit <= 50:
        raise ValueError("Search needs a query and a bounded limit (1-50)")
    if mode not in {"hybrid","lexical","semantic"}:
        raise ValueError("Unknown search mode")
    fts = lexical(db,query,provider=provider,project=project,since=since,until=until,limit=100) if mode!="semantic" else []
    semantic: list[tuple[int,float,int]] = []
    semantic_state = "not_requested" if mode=="lexical" else "unavailable"
    if mode != "lexical":
        try:
            if encoder is None:
                encoder = LocalEmbedding(CACHE, allow_download=False)
            semantic = nearest(db,query,encoder,provider=provider,project=project,
                               since=since,until=until,limit=100)
            semantic_state = "active" if semantic else "no_current_vectors"
        except (Unavailable, ImportError, OSError) as exc:
            if getattr(encoder, "remote", False):
                raise
            semantic_state = "unavailable_local_model"
            if mode=="semantic":
                raise ValueError("Semantic model unavailable; install/cache it explicitly") from exc
    ranks: dict[int,float] = {}
    evidence: dict[int,dict] = {}
    for position,(message_id,score) in enumerate(fts,1):
        ranks[message_id] = ranks.get(message_id,0) + 1/(60+position)
        evidence.setdefault(message_id,{})["fts_rank"] = position
    semantic_offsets: dict[int,int] = {}
    for position,(message_id,score,offset) in enumerate(semantic,1):
        semantic_offsets[message_id] = offset
        ranks[message_id] = ranks.get(message_id,0) + 1/(60+position)
        evidence.setdefault(message_id,{})["semantic_rank"] = position
        evidence[message_id]["semantic_similarity"] = round(score,4)
    ids = sorted(ranks,key=lambda mid:(-ranks[mid],mid))[:limit]
    hits = []
    for mid in ids:
        row = db.execute("""
            SELECT m.provider,m.sid,m.pos,m.role,m.text,m.timestamp,m.source,
            s.project FROM messages m JOIN sessions s
            ON s.provider=m.provider AND s.sid=m.sid WHERE m.id=?
        """,(mid,)).fetchone()
        if not row:
            continue
        offset = semantic_offsets.get(mid,0)
        excerpt = row["text"][max(0,offset-80):offset+650]
        hits.append({"provider":row["provider"],"session":row["sid"],
                     "position":row["pos"],"role":row["role"],"timestamp":row["timestamp"],
                     "project":row["project"],"source":row["source"],
                     "excerpt":excerpt,"excerpt_offset":max(0,offset-80),
                     "truncated":len(row["text"])>len(excerpt),
                     "score":round(ranks[mid],6),**evidence[mid]})
    report={"query":query,"mode":mode,"semantic_status":semantic_state,
            "embedding_model":getattr(encoder,"model_key",MODEL_KEY) if mode!="lexical" else None,
            "index_is_not_project_truth":True,"results":hits}
    if getattr(encoder,"remote",False):
        report["remote_usage"]=encoder.usage_summary()
    return report


def hook(db, provider: str, sources: list[tuple[str,Path]],
         exclude_projects: tuple[str,...] = ()) -> dict:
    # Only use metadata for locating persisted transcript, NEVER prompt or model
    # text carried in the hook payload. Hooks are best-effort, not the sole input.
    data = sys.stdin.buffer.read(65537)
    if len(data)>65536:
        return {"status":"ignored_large_hook"}
    try:
        payload=json.loads(data)
    except (ValueError,UnicodeError):
        return {"status":"ignored_invalid_hook"}
    if not isinstance(payload,dict):
        return {"status":"ignored_invalid_hook"}
    event=payload.get("hook_event_name")
    if event not in {"UserPromptSubmit","Stop","SessionEnd"}:
        return {"status":"ignored_event"}
    transcript=payload.get("transcript_path")
    if not isinstance(transcript,str) or not transcript:
        return {"status":"no_transcript"}
    roots=[root for p,root in sources if p==provider and root.is_dir()]
    if not roots:
        return {"status":"no_configured_source_root"}
    try:
        return ingest(db,Path(transcript).expanduser(),provider,roots,
                      finalized=event in {"Stop","SessionEnd"},
                      exclude_projects=exclude_projects)
    except (OSError,ValueError,sqlite3.Error):
        # Hook must not break the user's agent. A later backfill can recover.
        return {"status":"deferred_to_backfill"}


def backup(db, destination: Path) -> dict:
    destination=destination.expanduser().absolute()
    if destination.exists() or destination.is_symlink():
        raise ValueError("Refusing to overwrite a backup")
    destination.parent.mkdir(parents=True,exist_ok=True)
    # Atomic staging, only one private database backup, no history raw files.
    import tempfile
    fd,name=tempfile.mkstemp(prefix=".conversation-index-",dir=destination.parent)
    os.close(fd)
    temp=Path(name)
    try:
        if os.name!="nt": os.chmod(temp,0o600)
        copy=sqlite3.connect(str(temp))
        try:
            db.backup(copy)
        finally:
            copy.close()
        # Atomic create-only publication; a destination created concurrently
        # must never be replaced.
        os.link(temp,destination)
    finally:
        if temp.exists(): temp.unlink()
    return {"status":"backed_up","destination":str(destination),
            "warning":"Backup contains private searchable conversations"}



def embedding_encoder(args, *, search_only: bool = False):
    if args.embedding_provider == "local":
        return LocalEmbedding(CACHE,allow_download=getattr(args,"allow_download",False))
    if not args.allow_remote:
        raise ValueError("Remote embeddings require explicit --allow-remote")
    if search_only:
        requests, characters=1,4096
    else:
        requests=getattr(args,"max_remote_requests",0)
        characters=getattr(args,"max_remote_characters",0)
        if not (requests and characters):
            raise ValueError("Remote embed requires both --max-remote-requests and --max-remote-characters")
        if not (args.project or args.allow_all_projects):
            raise ValueError("Remote embed requires --project or explicit --allow-all-projects")
    return RemoteEmbedding(
        args.embedding_provider,model=args.embedding_model,
        dimensions=args.embedding_dimensions,allow_remote=True,
        max_requests=requests,max_characters=characters)


def embed_plan(db, args):
    # No network and no API credentials needed, including for a remote vendor.
    model,dimensions,key=configuration(args.embedding_provider,
                                        args.embedding_model,args.embedding_dimensions)
    from types import SimpleNamespace
    planned=SimpleNamespace(model_key=key,dimensions=dimensions)
    return embed_missing(db,planned,max_messages=args.max_messages,
                         batch_size=args.batch_size,project=args.project,
                         exclude_projects=tuple(args.exclude_project),
                         plan_only=True)

def main(argv=None) -> int:
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--db",type=Path,default=DB_DEFAULT)
    ap.add_argument("--source",action="append",default=[],
                    help="Optional provider:/trusted/source/root; repeatable")
    ap.add_argument("--exclude-project",action="append",default=[],
                    help="Do not ingest sessions whose persisted cwd contains this text")

    def provider_flags(parser):
        parser.add_argument("--embedding-provider",choices=["local",*SPECS],default="local")
        parser.add_argument("--embedding-model",help="Named supported model (defaults per provider)")
        parser.add_argument("--embedding-dimensions",type=int,help="Supported embedding vector length")
        parser.add_argument("--allow-remote",action="store_true",
                            help="Explicitly authorize sending text to selected external provider")
    sub=ap.add_subparsers(dest="action",required=True)
    sync=sub.add_parser("sync",help="Reconcile persisted history, including archives")
    sync.add_argument("--limit",type=int,default=0)
    hooks=sub.add_parser("hook")
    hooks.add_argument("--provider",choices=["codex","claude"],required=True)
    q=sub.add_parser("search")
    q.add_argument("query")
    q.add_argument("--mode",choices=["hybrid","lexical","semantic"],default="hybrid")
    q.add_argument("--provider",choices=["codex","claude"])
    q.add_argument("--project")
    q.add_argument("--since",help="ISO timestamp or YYYY-MM-DD, inclusive")
    q.add_argument("--until",help="ISO timestamp or YYYY-MM-DD, exclusive")
    q.add_argument("--limit",type=int,default=10)
    provider_flags(q)
    em=sub.add_parser("embed",help="Fill the semantic vector index incrementally")
    em.add_argument("--max-messages",type=int,default=200)
    em.add_argument("--batch-size",type=int,default=16)
    em.add_argument("--project",help="Limit indexing to this project substring")
    em.add_argument("--allow-all-projects",action="store_true",
                    help="Explicitly authorize all indexed projects for remote embedding")
    em.add_argument("--plan",action="store_true",help="Offline egress budget estimate; no credentials")
    em.add_argument("--max-remote-requests",type=int,default=0)
    em.add_argument("--max-remote-characters",type=int,default=0)
    provider_flags(em)
    em.add_argument("--allow-download",action="store_true",
                    help="Explicitly authorize local model download on first use")
    get=sub.add_parser("get")
    get.add_argument("--provider",choices=["codex","claude"],required=True)
    get.add_argument("--session",required=True)
    get.add_argument("--position",type=int,required=True)
    rem=sub.add_parser("forget",help="Delete a session from index (not original transcript)")
    rem.add_argument("--provider",choices=["codex","claude"],required=True)
    rem.add_argument("--session",required=True)
    rem.add_argument("--confirm",action="store_true")
    bk=sub.add_parser("backup")
    bk.add_argument("destination",type=Path)
    st=sub.add_parser("status")
    provider_flags(st)
    sub.add_parser("providers",help="Supported remote models and dimensions; no network")
    timeline=sub.add_parser("timeline",help="Recent indexed sessions by project")
    timeline.add_argument("--project")
    timeline.add_argument("--limit",type=int,default=30)
    args=ap.parse_args(argv)
    encoder=None
    try:
        db=open_db(args.db)
        sources=source_specs(args.source)
        try:
            if args.action=="sync":
                if args.limit<0: raise ValueError("Negative scan limit")
                output=scan(db,sources,limit=args.limit,
                            exclude_projects=tuple(args.exclude_project))
            elif args.action=="hook":
                output=hook(db,args.provider,sources,tuple(args.exclude_project))
            elif args.action=="search":
                encoder=(embedding_encoder(args,search_only=True)
                         if args.mode!="lexical" and args.embedding_provider!="local" else None)
                output=search(db,args.query,mode=args.mode,provider=args.provider,
                              project=args.project,since=args.since,
                              until=args.until,limit=args.limit,encoder=encoder)
            elif args.action=="embed":
                if args.plan:
                    output=embed_plan(db,args)
                else:
                    encoder=embedding_encoder(args)
                    output=embed_missing(db,encoder,max_messages=args.max_messages,
                                         batch_size=args.batch_size,project=args.project,
                                         exclude_projects=tuple(args.exclude_project))
                    if getattr(encoder,"remote",False):
                        output["remote_usage"]=encoder.usage_summary()
            elif args.action=="get":
                row=db.execute("""
                    SELECT m.role,m.text,m.timestamp,m.source,s.project FROM messages m
                    JOIN sessions s ON s.provider=m.provider AND s.sid=m.sid
                    WHERE m.provider=? AND m.sid=? AND m.pos=?
                """,(args.provider,args.session,args.position)).fetchone()
                output=dict(row) if row else {"status":"not_found"}
            elif args.action=="forget":
                if not args.confirm: raise ValueError("Explicit --confirm required for forget")
                output={"deleted_messages":forget(db,args.provider,args.session),
                        "source_transcript":"untouched"}
            elif args.action=="backup":
                output=backup(db,args.destination)
            elif args.action=="timeline":
                if not 1<=args.limit<=200: raise ValueError("Timeline limit must be 1-200")
                sql="""SELECT s.provider,s.sid,s.project,s.source,
                    count(m.id) count,max(m.timestamp) last_message
                    FROM sessions s LEFT JOIN messages m
                    ON m.provider=s.provider AND m.sid=s.sid WHERE 1=1"""
                values=[]
                if args.project:
                    sql+=" AND project_contains(s.project, ?)"; values.append(args.project)
                sql+=" GROUP BY s.provider,s.sid ORDER BY last_message DESC LIMIT ?"
                values.append(args.limit)
                output={"sessions":[dict(r) for r in db.execute(sql,values)],
                        "warning":"Indexed conversations, not current project state."}
            elif args.action=="providers":
                output={"local":{"model":"paraphrase-multilingual-MiniLM-L12-v2","dimensions":384},
                        "remote":vendor_models(),
                        "privacy":"Remote providers receive selected conversation text or search query only with --allow-remote"}
            else:
                output=status(db)
                model,dim,key=configuration(args.embedding_provider,args.embedding_model,args.embedding_dimensions)
                known=db.execute("""SELECT count(DISTINCT v.message_id) FROM vectors v
                    JOIN messages m ON m.id=v.message_id WHERE v.model=?
                    AND v.text_hash=m.text_hash AND v.chunk_index=0""",(key,)).fetchone()[0]
                output["selected_embedding"]={"provider":args.embedding_provider,
                                               "model":model,"dimensions":dim,
                                               "model_key":key,
                                               "current_messages":known,
                                               "pending_messages":output["messages"]-known}
        finally:
            db.close()
        print(json.dumps(output,ensure_ascii=False,indent=2))
        return 0
    except (OSError,ValueError,sqlite3.Error,Unavailable,RemoteEmbeddingError) as exc:
        error={"status":"blocked","reason":str(exc)}
        if getattr(encoder,"remote",False):
            error["remote_usage"]=encoder.usage_summary()
        print(json.dumps(error,ensure_ascii=False),file=sys.stderr)
        return 2


if __name__=="__main__":
    raise SystemExit(main())
