"""Collect local embedding results in the Compose backend, without a chat request."""

import asyncio
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

from flowpay.core.config import load_settings
from flowpay.core.execution.resources import RuntimeResources
from flowpay.core.knowledge import PostgresVectorStore
from flowpay.core.llm.embedding.ollama import ollama_identity, retrieval_input
from flowpay.dataset import require_dataset
from scripts.benchmark import evidence


class Capture:
    def __init__(self) -> None:
        self.results: list[dict] = []

    async def emit(self, kind: str, payload: dict, *args, **kwargs) -> None:
        if kind == "knowledge.response":
            self.results = payload["results"]


async def main() -> None:
    config = load_settings(Path("/app/backend/configs/local.toml"))
    dsn = os.environ[config.knowledge_url_env]
    if urlsplit(config.embedding.base_url).hostname != "ollama" or urlsplit(dsn).hostname != "postgres":
        raise RuntimeError("Use the local Compose backend with Ollama and PostgreSQL")
    model = await ollama_identity(config.embedding)
    path = require_dataset() / "benchmark/design/benchmark_blueprints.jsonl"
    rows = (json.loads(line) for line in path.read_text(encoding="utf-8").splitlines())
    cases = [r for r in rows if r["question_type"] in ("simple_retrieval", "multi_document")]
    if len(cases) != 120 or any(c["conversation"]["mode"] == "progressive_disclosure" for c in cases):
        raise ValueError("Unexpected single-turn benchmark split")
    alignment = evidence.chunk_alignment()
    collection = config.knowledge_collection_id
    store = PostgresVectorStore(dsn)
    try:
        runtime = RuntimeResources(config, knowledge=store, vectors=store)
        with store.pool.connection() as db:
            counts = db.execute(
                "SELECT COUNT(DISTINCT doc_id) AS docs, COUNT(embedding) AS vectors "
                "FROM chunks WHERE collection_id=%s", (collection,),
            ).fetchone()
        print(json.dumps({"model": model.model, "dim": config.embedding.dimensions,
                          "digest": model.digest, "counts": counts}))
        for case in cases:
            capture = Capture()
            retriever = runtime.document_retriever(capture)
            if retriever is None:
                raise RuntimeError("Document retriever is disabled")
            await retriever.search(collection, retrieval_input(case["question"]), limit=30)
            gold = sorted(set(evidence.expected_ids(case["question_id"])[0]))
            if len(capture.results) != 30 or not gold:
                raise ValueError(f"Missing candidates or evidence for {case['question_id']}")
            matches = [
                evidence.evidence_ids(
                    [{"type": "knowledge.response", "payload": {"results": [result]}}],
                    alignment,
                )
                for result in capture.results
            ]
            print(json.dumps({
                "qid": case["question_id"], "split": case["split"],
                "kind": case["question_type"], "gold": gold,
                "ids": [item["id"] for item in capture.results], "matches": matches,
            }))
    finally:
        store.close()


if __name__ == "__main__":
    asyncio.run(main())
