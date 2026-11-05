"""Offline verification of persisted reader, durable store and hybrid search."""
from __future__ import annotations

import io
import json
from pathlib import Path
import os
import sys
import tempfile
import unittest
from unittest.mock import patch

BASE=Path(__file__).resolve().parent
sys.path.insert(0,str(BASE))
import history
import store
import semantic
import conversation_index as cli


def jsonl(path: Path, records: list[dict], *, incomplete: bool = False):
    data="".join(json.dumps(x,ensure_ascii=False)+"\n" for x in records)
    if incomplete: data+='{"type": "event_msg"'
    path.write_text(data,encoding="utf-8")


def codex_records():
    return [
        {"type":"session_meta","timestamp":"2026-10-01T00:00:00Z",
         "payload":{"id":"cx-001","cwd":"/test/project"}},
        {"type":"response_item","timestamp":"2026-10-01T00:00:01Z",
         "payload":{"type":"message","role":"developer",
                    "content":[{"type":"input_text","text":"SECRET SYSTEM"}]}},
        {"type":"response_item","timestamp":"2026-10-01T00:00:02Z",
         "payload":{"type":"message","role":"user","content":[{"type":"input_text","text":"DUPLICATE protocol user"}]}},
        {"type":"event_msg","timestamp":"2026-10-01T00:00:02Z",
         "payload":{"type":"user_message","message":"Remember the backup decision?"}},
        {"type":"event_msg","timestamp":"2026-10-01T00:00:03Z",
         "payload":{"type":"agent_message","message":"not final","phase":"commentary"}},
        {"type":"response_item","timestamp":"2026-10-01T00:00:04Z",
         "payload":{"type":"function_call","name":"shell","arguments":"SECRET TOOL"}},
        {"type":"event_msg","timestamp":"2026-10-01T00:00:05Z",
         "payload":{"type":"agent_message","message":"We selected local backups.","phase":"final_answer"}},
    ]


def claude_records():
    return [
        {"type":"user","sessionId":"cl-001","cwd":"/test/work","uuid":"u1",
         "timestamp":"2026-09-01T00:00:00Z","message":{"role":"user","content":"Why use staging?"}},
        {"type":"assistant","sessionId":"cl-001","uuid":"a1",
         "timestamp":"2026-09-01T00:00:01Z",
         "message":{"content":[{"type":"text","text":"intermediate commentary"}]}},
        {"type":"assistant","sessionId":"cl-001","uuid":"a2",
         "timestamp":"2026-09-01T00:00:02Z",
         "message":{"content":[{"type":"text","text":"Use a staging token."}]}},
        {"type":"user","sessionId":"cl-001","uuid":"tool1",
         "message":{"role":"user","content":[{"type":"tool_result","content":"PRIVATE TOOL"}]}},
        {"type":"user","sessionId":"cl-001","uuid":"u2",
         "timestamp":"2026-09-01T00:00:03Z","message":{"content":"What next?"}},
        {"type":"assistant","sessionId":"cl-001","uuid":"a3",
         "timestamp":"2026-09-01T00:00:04Z",
         "message":{"content":[{"type":"text","text":"Check permissions."}]}},
        {"type":"assistant","sessionId":"cl-001","uuid":"side","isSidechain":True,
         "message":{"content":[{"type":"text","text":"SECRET AGENT"}]}}
    ]


class MockEncoder:
    def encode(self,texts):
        vectors=[]
        for text in texts:
            v=[0.0]*384
            # The query and English document have no shared lexical terms.
            if "backup" in text.lower() or "резервных" in text.lower():
                v[0]=1.0
            elif "staging" in text.lower() or "пробный" in text.lower():
                v[1]=1.0
            else:
                v[2]=1.0
            vectors.append(v)
        return vectors


class HistoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name).resolve()
        self.cx=self.root/"codex"
        self.cl=self.root/"claude"
        self.cx.mkdir(); self.cl.mkdir()
        self.db=store.open_db(self.root/"private.sqlite3")
        self.addCleanup(self.db.close)

    def write_codex(self,incomplete=False):
        path=self.cx/"rollout-abc.jsonl"
        jsonl(path,codex_records(),incomplete=incomplete)
        return path

    def write_claude(self):
        path=self.cl/"cl-001.jsonl"
        jsonl(path,claude_records())
        return path

    def test_codex_final_and_typed_only(self):
        result=history.parse(self.write_codex(),"codex")
        self.assertEqual(result["session_id"],"cx-001")
        self.assertEqual([(m["role"],m["text"]) for m in result["messages"]],
                         [("user","Remember the backup decision?"),
                          ("assistant","We selected local backups.")])

    def test_codex_preserves_record_order_with_missing_timestamps(self):
        path=self.cx/"without-time.jsonl"
        jsonl(path,[{"type":"event_msg","payload":{"type":kind,"message":text,**extra}}
                    for kind,text,extra in [("user_message","U1",{}),
                                            ("agent_message","A1",{"phase":"final"}),
                                            ("user_message","U2",{}),
                                            ("agent_message","A2",{"phase":"final"})]])
        self.assertEqual([m["text"] for m in history.parse(path,"codex")["messages"]],
                         ["U1","A1","U2","A2"])

    def test_codex_declared_subagent_is_excluded(self):
        records=codex_records()
        records[0]["payload"]["source"]="subagent"
        path=self.cx/"child.jsonl"
        jsonl(path,records)
        self.assertEqual(history.parse(path,"codex")["messages"],[])

    def test_claude_typed_text_with_image_is_not_lost(self):
        path=self.cl/"with-image.jsonl"
        jsonl(path,[{"type":"user","sessionId":"cl-image","uuid":"typed",
            "message":{"content":[{"type":"text","text":"Look at this mockup"},
                                  {"type":"image","source":{"type":"base64","data":"PRIVATE"}}]}}])
        result=history.parse(path,"claude")
        self.assertEqual([m["text"] for m in result["messages"]],["Look at this mockup"])
        self.assertNotIn("PRIVATE",repr(result))

    def test_claude_last_answer_not_assumed_final_during_backfill(self):
        result=history.parse(self.write_claude(),"claude")
        self.assertEqual([m["text"] for m in result["messages"]],
                         ["Why use staging?","What next?"])
        finalized=history.parse(self.cl/"cl-001.jsonl","claude",finalized=True)
        self.assertEqual(finalized["messages"],result["messages"])
        self.assertNotIn("SECRET AGENT",repr(finalized))

    def test_claude_only_explicit_final_is_accepted(self):
        data=claude_records()
        data[2]["message"]["stop_reason"]="end_turn"
        path=self.cl/"complete.jsonl"
        jsonl(path,data)
        texts=[m["text"] for m in history.parse(path,"claude",finalized=True)["messages"]]
        self.assertIn("Use a staging token.",texts)
        self.assertNotIn("intermediate commentary",texts)
        self.assertNotIn("Check permissions.",texts)

    def test_ambiguous_codex_formats_preserve_prior_snapshot(self):
        path=self.write_codex()
        store.ingest(self.db,path,"codex",[self.cx])
        old=[tuple(row) for row in self.db.execute("SELECT pos,role,text FROM messages ORDER BY pos")]
        data=codex_records()
        data.insert(1,{"type":"response_item","timestamp":"2026-10-01T00:00:01Z",
            "payload":{"type":"message","role":"user",
                       "internal_chat_message_metadata_passthrough":{"content_item_kinds":["user.text"]},
                       "content":[{"type":"input_text","text":"Earlier user"}]}})
        jsonl(path,data)
        with self.assertRaises(ValueError):
            store.ingest(self.db,path,"codex",[self.cx])
        self.assertEqual(old,[tuple(row) for row in self.db.execute("SELECT pos,role,text FROM messages ORDER BY pos")])

    def test_codex_mirrored_repeated_messages_are_preserved_once_each(self):
        path=self.cx/"mirrored.jsonl"
        data=[]
        for text in ("same", "same"):
            data.extend([
                {"type":"response_item","payload":{"type":"message","role":"user",
                    "internal_chat_message_metadata_passthrough":{"content_item_kinds":["user.text"]},
                    "content":[{"type":"input_text","text":text}]}},
                {"type":"event_msg","payload":{"type":"user_message","message":text}},
            ])
        jsonl(path,data)
        self.assertEqual([m["text"] for m in history.parse(path,"codex")["messages"]],
                         ["same","same"])

    def test_conflicting_moved_snapshot_does_not_overwrite_history(self):
        original=self.write_codex()
        store.ingest(self.db,original,"codex",[self.cx])
        moved=self.cx/"other.jsonl"
        moved.write_text(original.read_text().replace("local backups","old backups"))
        self.assertEqual(store.ingest(self.db,moved,"codex",[self.cx])["status"],"ambiguous_snapshot")
        self.assertIn("local backups",self.db.execute("SELECT text FROM messages WHERE role='assistant'").fetchone()[0])

    def test_incomplete_line_does_not_destroy_previous_capture(self):
        path=self.write_codex(incomplete=True)
        out=store.ingest(self.db,path,"codex",[self.cx])
        self.assertEqual(out["messages"],2)
        self.assertEqual(store.status(self.db)["messages"],2)
        path.write_text(path.read_text(encoding="utf-8")+
                        '\n{"type": "event_msg","payload": "bad"}\n',encoding="utf-8")
        with self.assertRaises(ValueError):
            store.ingest(self.db,path,"codex",[self.cx])
        self.assertEqual(store.status(self.db)["messages"],2)

    def test_repeated_and_moved_transcript_do_not_duplicate(self):
        path=self.write_codex()
        store.ingest(self.db,path,"codex",[self.cx])
        self.assertEqual(store.ingest(self.db,path,"codex",[self.cx])["status"],"unchanged")
        moved=self.cx/"archived"
        moved.mkdir()
        new_path=moved/path.name
        path.rename(new_path)
        store.ingest(self.db,new_path,"codex",[self.cx])
        self.assertEqual(store.status(self.db)["sessions"],1)
        self.assertEqual(store.status(self.db)["messages"],2)

    def test_index_survives_raw_file_deletion(self):
        path=self.write_codex()
        store.ingest(self.db,path,"codex",[self.cx])
        path.unlink()
        self.assertEqual(store.status(self.db)["messages"],2)
        results=cli.search(self.db,"backup",mode="lexical")
        self.assertTrue(results["results"])

    def test_fts_and_local_semantic_cross_language(self):
        self.write_codex(); self.write_claude()
        store.scan(self.db,[("codex",self.cx),("claude",self.cl)])
        hit=cli.search(self.db,"backup",mode="lexical")
        self.assertEqual(hit["results"][0]["session"],"cx-001")
        enriched=semantic.embed_missing(self.db,MockEncoder())
        self.assertGreater(enriched["embedded_messages"],0)
        cross=cli.search(self.db,"пробный",mode="semantic",encoder=MockEncoder())
        self.assertEqual(cross["semantic_status"],"active")
        self.assertTrue(any(x["session"]=="cl-001" for x in cross["results"][:3]))
        hybrid=cli.search(self.db,"backup",mode="hybrid",encoder=MockEncoder())
        self.assertEqual(hybrid["results"][0]["session"],"cx-001")

    def test_edited_text_invalidates_semantic_vector(self):
        path=self.write_codex()
        store.ingest(self.db,path,"codex",[self.cx])
        semantic.embed_missing(self.db,MockEncoder())
        data=path.read_text(encoding="utf-8")
        path.write_text(data.replace("local backups","remote storage"),encoding="utf-8")
        store.ingest(self.db,path,"codex",[self.cx])
        self.assertEqual(store.status(self.db)["semantic_vectors_pending"],1)
        semantic.embed_missing(self.db,MockEncoder())
        self.assertEqual(store.status(self.db)["semantic_vectors_pending"],0)

    def test_secret_redaction(self):
        self.assertNotIn("sk-ABCDEFGHIJKLOPQRST",
                         store.scrub("Token sk-ABCDEFGHIJKLOPQRST"))
        self.assertNotIn("plain_secret",
                         store.scrub("API_KEY=plain_secret"))

    def test_symlink_and_subagent_refused(self):
        path=self.write_codex()
        link=self.cx/"alias.jsonl"
        link.symlink_to(path)
        with self.assertRaises(ValueError):
            store.ingest(self.db,link,"codex",[self.cx])
        other=self.root/"foreign.jsonl"
        jsonl(other,codex_records())
        with self.assertRaises(ValueError):
            store.ingest(self.db,other,"codex",[self.cx])
        child=self.cx/"subagents"/"agent-1.jsonl"
        child.parent.mkdir()
        jsonl(child,codex_records())
        self.assertEqual(store.scan(self.db,[("codex",self.cx)])["counts"]["indexed"],1)

    def test_hook_uses_persisted_file_not_prompt_payload(self):
        path=self.write_codex()
        payload={"transcript_path":str(path),"hook_event_name":"Stop",
                 "prompt":"DO NOT EVER PERSIST THIS PROMPT","last_assistant_message":"SECRET HOOK"}
        mock_stdin=type("I",(),{"buffer":io.BytesIO(json.dumps(payload).encode())})()
        with patch.object(sys,"stdin",mock_stdin):
            result=cli.hook(self.db,"codex",[("codex",self.cx)])
        self.assertEqual(result["status"],"indexed")
        texts=[x[0] for x in self.db.execute("SELECT text FROM messages").fetchall()]
        self.assertNotIn("DO NOT EVER PERSIST THIS PROMPT"," ".join(texts))
        self.assertNotIn("SECRET HOOK"," ".join(texts))

    def test_backup_and_forget(self):
        path=self.write_codex()
        store.ingest(self.db,path,"codex",[self.cx])
        out=cli.backup(self.db,self.root/"backup.sqlite")
        self.assertEqual(out["status"],"backed_up")
        with self.assertRaises(ValueError):
            cli.backup(self.db,self.root/"backup.sqlite")
        self.assertEqual(store.forget(self.db,"codex","cx-001"),2)
        self.assertEqual(store.status(self.db)["messages"],0)
        # A normal backfill must respect the durable forget tombstone.
        self.assertEqual(store.ingest(self.db,path,"codex",[self.cx])["status"],"forgotten")
        self.assertEqual(store.status(self.db)["messages"],0)

    def test_forget_between_parse_and_write_prevents_reimport(self):
        path=self.write_codex()
        other=store.open_db(self.root/"private.sqlite3")
        self.addCleanup(other.close)
        original=store.parse
        def parse_then_forget(*args, **kwargs):
            parsed=original(*args,**kwargs)
            store.forget(other,"codex","cx-001")
            return parsed
        with patch.object(store,"parse",side_effect=parse_then_forget):
            result=store.ingest(self.db,path,"codex",[self.cx])
        self.assertEqual(result["status"],"forgotten")
        self.assertEqual(store.status(self.db)["messages"],0)

    def test_vector_calculated_for_old_text_is_not_committed(self):
        store.ingest(self.db,self.write_codex(),"codex",[self.cx])
        other=store.open_db(self.root/"private.sqlite3")
        self.addCleanup(other.close)
        class EditingEncoder(MockEncoder):
            def encode(inner_self,texts):
                with other:
                    other.execute("UPDATE messages SET text=?,text_hash=? WHERE text=?",
                                  ("changed",store.sha("changed"),texts[0]))
                return super().encode(texts)
        semantic.embed_missing(self.db,EditingEncoder(),max_messages=1)
        self.assertEqual(self.db.execute("SELECT count(*) FROM vectors").fetchone()[0],0)

    def test_semantic_retrieves_interior_of_long_final(self):
        records=codex_records()
        final=records[-1]
        final["payload"]["message"]=("Noise " * 200) + "staging token" + (" noise" * 180)
        path=self.cx/"long.jsonl"
        jsonl(path,records)
        store.ingest(self.db,path,"codex",[self.cx])
        sem=semantic.embed_missing(self.db,MockEncoder())
        self.assertGreater(sem["embedded_chunks"],1)
        res=cli.search(self.db,"пробный",mode="semantic",encoder=MockEncoder())
        self.assertTrue(res["results"])
        self.assertIn("staging token",res["results"][0]["excerpt"])

    def test_fails_closed_unknown_codex_user_shape(self):
        path=self.cx/"not-typed.jsonl"
        jsonl(path,[{"type":"response_item","payload":{"type":"message","role":"user",
                    "content":[{"type":"input_text","text":"DEVELOPER INJECTION"}]}}])
        self.assertEqual(history.parse(path,"codex")["messages"],[])

    def test_offline_semantic_missing_is_not_claimed(self):
        path=self.write_codex()
        store.ingest(self.db,path,"codex",[self.cx])
        with patch.object(cli,"LocalEmbedding",side_effect=semantic.Unavailable("missing")):
            result=cli.search(self.db,"backup",mode="hybrid")
            self.assertEqual(result["semantic_status"],"unavailable_local_model")
            self.assertTrue(result["results"])
            with self.assertRaises(ValueError):
                cli.search(self.db,"backup",mode="semantic")


if __name__=="__main__":
    unittest.main()
