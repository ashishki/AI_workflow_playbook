"""Provider contract tests. Synthetic text and intercepted HTTP; no live requests."""
from __future__ import annotations

import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import providers
import semantic
import store
import conversation_index as cli


def mock_transport(calls: list):
    def send(request, timeout: int):
        body = json.loads(request.data.decode("utf-8"))
        calls.append((request.full_url,body,dict(request.header_items()),timeout))
        url = request.full_url
        if url.endswith("openai.com/v1/embeddings") or "api.voyageai.com" in url:
            texts = body["input"]
            dims = body.get("dimensions",body.get("output_dimension"))
            # Emulate reverse provider ordering: client must reorder by index.
            data = [{"index":i, "embedding":[1.0 if j == i % dims else 0.01 for j in range(dims)]}
                    for i in reversed(range(len(texts)))]
            return {"data":data,"usage":{"total_tokens":len(texts)*12}}
        assert "embedContentConfig" not in body
        dims = body["outputDimensionality"]
        return {"embedding":{"values":[1.0]+[0.01]*(dims-1)}}
    return send


class ProvidersTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.db = store.open_db(self.root/"index.sqlite3")
        self.addCleanup(self.db.close)
        with self.db:
            self.db.execute("""INSERT INTO sessions(provider,sid,project,source,first_seen,last_seen)
                VALUES('codex','first','/sandbox/example','/tmp/synthetic','2026','2026')""")
            for idx,word in enumerate(("backup discussion", "staging token change")):
                self.db.execute("""INSERT INTO messages(provider,sid,pos,role,text,text_hash,timestamp,source)
                    VALUES('codex','first',?,'user',?,?,'2026-10-01','/tmp/synthetic')""",
                    (idx,word,store.sha(word)))

    def remote(self,provider="openai",**kwargs):
        calls=[]
        args={"allow_remote":True,"max_requests":20,"max_characters":100000,
              "transport":mock_transport(calls),"key":"synthetic-key"}
        args.update(kwargs)
        return providers.RemoteEmbedding(provider,**args),calls

    def test_available_models_without_keys(self):
        for provider in ("openai","voyage","gemini"):
            model,dim,key=providers.configuration(provider)
            self.assertIn(provider,key)
            self.assertGreater(dim,0)
            self.assertIn(model,providers.SPECS[provider]["models"])
        with self.assertRaises(ValueError):
            providers.configuration("unknown")

    def test_no_remote_without_explicit_consent(self):
        with self.assertRaises(providers.RemoteEmbeddingError):
            providers.RemoteEmbedding("openai",key="synthetic-key",
                                      max_requests=1,max_characters=100)
        with self.assertRaises(providers.RemoteEmbeddingError):
            providers.RemoteEmbedding("openai",allow_remote=True,
                                      key="synthetic-key")
        with self.assertRaises(ValueError):
            providers.configuration("openai","arbitrary-model")

    def test_openai_document_and_query_batched(self):
        encoder,calls=self.remote("openai")
        doc=encoder.encode_document(["alpha","beta"])
        query=encoder.encode_query(["gamma"])
        self.assertEqual(len(doc),2)
        self.assertEqual(len(doc[0]),384)
        self.assertEqual(len(query),1)
        self.assertEqual([x[1]["model"] for x in calls],["text-embedding-3-small"]*2)
        self.assertEqual(calls[0][1]["dimensions"],384)
        self.assertEqual(encoder.usage_summary()["usage_tokens_observed"],36)
        self.assertEqual(encoder.sent_characters,len("alphabetagamma"))

    def test_voyage_search_has_separate_query_type(self):
        encoder,calls=self.remote("voyage")
        encoder.encode_document(["source"])
        encoder.encode_query(["question"])
        self.assertEqual([c[1]["input_type"] for c in calls],["document","query"])
        self.assertEqual(calls[0][1]["truncation"],False)
        self.assertEqual(calls[0][1]["output_dimension"],512)

    def test_gemini_uses_asymmetric_tasks_and_bounded_per_text_calls(self):
        encoder,calls=self.remote("gemini")
        encoder.encode_document(["one","two"])
        encoder.encode_query(["three"])
        self.assertEqual(len(calls),3)
        self.assertEqual([c[1]["taskType"] for c in calls],
                         ["RETRIEVAL_DOCUMENT","RETRIEVAL_DOCUMENT","RETRIEVAL_QUERY"])
        self.assertIn("x-goog-api-key",[name.lower() for name in calls[0][2]])
        self.assertEqual(len(encoder.encode_query(["four"])[0]),768)
        self.assertFalse(encoder.usage_summary()["usage_complete"])

    def test_gemini_2_uses_documented_retrieval_prefixes(self):
        encoder,calls=self.remote("gemini",model="gemini-embedding-2")
        encoder.encode_document(["stored message"])
        encoder.encode_query(["why?"])
        self.assertEqual(calls[0][1]["content"]["parts"][0]["text"],
                         "title: none | text: stored message")
        self.assertEqual(calls[1][1]["content"]["parts"][0]["text"],
                         "task: search result | query: why?")
        self.assertNotIn("taskType",calls[0][1])

    def test_project_scope_is_literal_for_remote_egress(self):
        encoder,calls=self.remote("openai")
        semantic.embed_missing(self.db,encoder,project="%")
        semantic.embed_missing(self.db,encoder,project="exampl_")
        self.assertEqual(calls,[])
        semantic.embed_missing(self.db,encoder,project="EXAMPLE",exclude_projects=("EXAMPLE",))
        self.assertEqual(calls,[])
        semantic.embed_missing(self.db,encoder,project="EXAMPLE")
        before=len(calls)
        self.assertGreater(before,0)
        cli.search(self.db,"private query",mode="hybrid",encoder=encoder,project="%")
        self.assertEqual(len(calls),before)

    def test_scoped_search_never_sends_query_when_project_lacks_vectors(self):
        encoder,calls=self.remote("openai")
        semantic.embed_missing(self.db,encoder,max_messages=3)
        before=len(calls)
        result=cli.search(self.db,"secret project",mode="hybrid",
                          encoder=encoder,project="other-project")
        self.assertEqual(result["semantic_status"],"no_current_vectors")
        self.assertEqual(len(calls),before)

    def test_no_key_or_payload_in_error(self):
        leak="MY_HIDDEN_TOKEN_MUST_NOT_LEAK"
        def bad(request, timeout):
            raise RuntimeError(f"response echoes {leak}")
        encoder=providers.RemoteEmbedding("openai",allow_remote=True,
              max_requests=1,max_characters=100,key=leak,transport=bad)
        with self.assertRaises(providers.RemoteEmbeddingError) as cm:
            encoder.encode_document(["private-conversation"])
        self.assertNotIn(leak,str(cm.exception))
        self.assertNotIn("private-conversation",str(cm.exception))
        self.assertEqual(encoder.sent_requests,1)

    def test_budget_caps_before_network_and_usage_receipt(self):
        encoder,calls=self.remote("openai",max_requests=1,max_characters=5)
        encoder.encode_query(["hello"])
        with self.assertRaises(providers.RemoteEmbeddingError):
            encoder.encode_query(["hi"])
        self.assertEqual(len(calls),1)
        encoder2,calls2=self.remote("voyage",max_requests=3,max_characters=2)
        with self.assertRaises(providers.RemoteEmbeddingError):
            encoder2.encode_document(["long private text"])
        self.assertEqual(len(calls2),0)

    def test_rebuild_vectors_on_provider_change_without_touching_fts(self):
        openai,calls1=self.remote("openai")
        result=semantic.embed_missing(self.db,openai,max_messages=4)
        self.assertEqual(result["embedded_messages"],2)
        self.assertEqual(len(calls1),2)
        self.assertEqual(self.db.execute("SELECT count(*) FROM vectors").fetchone()[0],2)
        voyage,calls2=self.remote("voyage")
        old=cli.search(self.db,"backup",mode="semantic",encoder=openai)
        self.assertEqual(old["results"][0]["session"],"first")
        result=semantic.embed_missing(self.db,voyage,max_messages=4)
        self.assertEqual(result["embedded_messages"],2)
        self.assertEqual(result["model"],voyage.model_key)
        self.assertEqual(len(self.db.execute("SELECT model FROM vectors").fetchall()),2)
        self.assertTrue(all(row["model"]==voyage.model_key
                            for row in self.db.execute("SELECT model FROM vectors")))
        old_calls=len(calls1)
        missing=cli.search(self.db,"backup",mode="hybrid",encoder=openai)
        self.assertEqual(missing["semantic_status"],"no_current_vectors")
        self.assertEqual(len(calls1),old_calls)  # do not transmit query without vectors
        self.assertTrue(cli.search(self.db,"backup",mode="lexical")["results"])
        found=cli.search(self.db,"backup",mode="semantic",encoder=voyage)
        self.assertEqual(found["semantic_status"],"active")
        self.assertGreater(len(calls2),2)

    def test_plan_does_not_require_api_credentials_or_network(self):
        with patch.dict(os.environ,{"OPENAI_API_KEY":""}):
            out=io.StringIO()
            with contextlib.redirect_stdout(out):
                code=cli.main(["--db",str(self.root/"index.sqlite3"),"embed",
                     "--embedding-provider","openai","--plan","--max-messages","10"])
            self.assertEqual(code,0)
            plan=json.loads(out.getvalue())
            self.assertEqual(plan["status"],"plan_only")
            self.assertEqual(plan["network_requests"],0)
            self.assertEqual(plan["messages"],2)

    def test_real_cli_blocks_remote_without_scope_or_budget(self):
        args=["--db",str(self.root/"index.sqlite3"),"embed",
              "--embedding-provider","openai","--allow-remote"]
        with patch.dict(os.environ,{"OPENAI_API_KEY":"synthetic-key"}):
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(cli.main(args),2)
                self.assertEqual(cli.main(args+["--max-remote-requests","5",
                                       "--max-remote-characters","5000"]),2)

    def test_old_local_schema_remains_usable(self):
        from semantic import MODEL_KEY
        model,dim,key=providers.configuration("local")
        self.assertEqual(key,MODEL_KEY)
        self.assertEqual(dim,384)
        self.assertEqual(semantic.unpack(semantic.pack([1.0]*384))[0],
                         semantic.unpack(semantic.pack([1.0]*384))[0])
        self.assertEqual(store.status(self.db)["messages"],2)


if __name__=="__main__":
    unittest.main()
