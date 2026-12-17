"""离线比较直接截取和按来源分散的检索结果。仅依赖标准库。"""

import argparse
import json
from collections import Counter
from collections.abc import Sequence
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path


def document(chunk: str) -> str:
    return chunk.partition("#")[0]


def select(ids: Sequence[str], k: int = 10, per_doc: int = 2) -> list[int]:
    """只接收排名和片段标识，不读取标准答案。返回选中片段的原始下标。"""
    if k < 1 or per_doc < 1:
        raise ValueError("k 和 per_doc 必须为正数")
    seen = Counter()
    chosen, remaining = [], []
    for i, chunk in enumerate(ids):
        doc = document(chunk)
        (chosen if seen[doc] < per_doc else remaining).append(i)
        seen[doc] += 1
        if len(chosen) == k:
            break
    return (chosen + remaining)[:k]


def score(row: dict, indices: Sequence[int]) -> Counter:
    """按题去重后汇总，文档和小节分别计分。"""
    gold = set(row["gold"])
    expected = {document(item) for item in gold}
    docs = {document(row["ids"][i]) for i in indices}
    sections = {s for i in indices for s in row["matches"][i]}
    return Counter(
        docs=len(expected & docs), expected=len(expected),
        sections=len(gold & sections), gold=len(gold),
        complete=int(expected <= docs), all_sections=int(gold <= sections), n=1,
    )


def evaluate(rows: list[dict], diversify: bool) -> Counter:
    totals = Counter()
    for row in rows:
        indices = select(row["ids"]) if diversify else range(10)
        totals.update(score(row, indices))
    return totals


def report(path: Path) -> None:
    meta, *rows = map(json.loads, path.read_text(encoding="utf-8-sig").splitlines())
    if Counter(r["split"] for r in rows) != {"dev": 24, "test": 96}:
        raise ValueError("需要完整的 24 道开发题和 96 道测试题")
    if len({r["qid"] for r in rows}) != len(rows):
        raise ValueError("题号重复")
    if any(len(r["ids"]) != 30 or len(r["matches"]) != 30 or not r["gold"] for r in rows):
        raise ValueError("每题需要 30 个候选片段、对应的小节映射和非空目标")
    print(meta["model"], meta["dim"], meta["counts"])
    print("| 分组 | 策略 | 文档召回率 | 小节召回率 | 文档全部命中 | 小节全部命中 |")
    print("|---|---|---|---|---|---|")
    test = [r for r in rows if r["split"] == "test"]
    groups = {
        "开发集": [r for r in rows if r["split"] == "dev"],
        "测试集": test,
        "简单检索": [r for r in test if r["kind"] == "simple_retrieval"],
        "跨文档": [r for r in test if r["kind"] == "multi_document"],
    }
    for label, group in groups.items():
        if not group:
            raise ValueError(f"缺少分组 {label}")
        for diverse, strategy in [(False, "Top-10"), (True, "按文档筛选")]:
            counts = evaluate(group, diverse)
            cells = [label, strategy]
            for key, denom in (("docs", "expected"), ("sections", "gold"),
                               ("complete", "n"), ("all_sections", "n")):
                x, y = counts[key], counts[denom]
                pct = (Decimal(x * 100) / y).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
                cells.append(f"{x}/{y} ({pct}%)")
            print("| " + " | ".join(cells) + " |")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidates", type=Path, help="collect.py 生成的本地 JSONL 文件")
    report(parser.parse_args().candidates)
