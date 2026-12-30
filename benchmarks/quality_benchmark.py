#!/usr/bin/env python3
"""HADS answer-quality benchmark.

Asks each question three times per model, with three contexts built from the
same HADS document:

  full       the whole document, as written (manifest included)
  spec_bug   only [SPEC] and [BUG] blocks (what the manifest says to read first)
  spec_only  only [SPEC] blocks (the basis of the token-reduction figure)

A separate judge model, which does not see the condition, grades each answer
against a reference answer. Questions and references are in
quality_questions.json; each question records which block type holds the answer.

Usage:
  OPENROUTER_API_KEY=... python3 benchmarks/quality_benchmark.py
Requires: tiktoken (token counts), network access to openrouter.ai.
"""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))
from hads.parser import parse, to_markdown  # noqa: E402

import tiktoken  # noqa: E402

ANSWER_MODELS = [
    "mistralai/mistral-5-nano",
    "qwen/qwen4-35b-a3b",
    "anthropic/claude-haiku-5.5",
]
JUDGE_MODEL = "openai/gpt-5.6-terra"
CONDITIONS = ("full", "spec_bug", "spec_only")
QUESTIONS_PATH = REPO_ROOT / "benchmarks" / "quality_questions.json"
RESULTS_PATH = REPO_ROOT / "benchmarks" / "quality_results.json"
ENC = tiktoken.get_encoding("cl100k_base")

ANSWER_SYSTEM = (
    "Answer the question using only the document below. Be brief. "
    "If the document does not contain the answer, say that it does not."
)
JUDGE_SYSTEM = (
    "You grade answers to questions about technical documentation. You get a question, "
    "a reference answer and a candidate answer. Reply with JSON only: "
    '{"verdict": "correct"} or {"verdict": "incorrect"}. '
    "An answer is correct if it states the key facts of the reference answer without "
    "contradicting it; extra detail is fine. Saying the document does not contain the "
    "answer is incorrect, except where the reference itself says the fact is not "
    "confirmed or not specified and the candidate says the same."
)


def chat(model: str, system: str, user: str, max_tokens: int = 1200) -> str:
    body = json.dumps({
        "model": model,
        "temperature": 0,
        "max_tokens": max_tokens,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
    }).encode()
    req = urllib.request.Request(
        "https://openrouter.ai/api/v1/chat/completions",
        data=body,
        headers={
            "Authorization": f"Bearer {os.environ['OPENROUTER_API_KEY']}",
            "Content-Type": "application/json",
        },
    )
    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                data = json.load(resp)
            return (data["choices"][0]["message"]["content"] or "").strip()
        except Exception:  # network or provider error: back off and retry
            if attempt == 4:
                raise
            time.sleep(2 ** attempt * 3)
    return ""


def contexts(path: Path) -> dict[str, str]:
    text = path.read_text(encoding="utf-8")
    doc = parse(text)
    return {
        "full": text,
        "spec_bug": to_markdown(doc, include_types=["SPEC", "BUG"]),
        "spec_only": to_markdown(doc, include_types=["SPEC"]),
    }


def judge(question: str, ref: str, answer: str) -> str:
    out = chat(
        JUDGE_MODEL,
        JUDGE_SYSTEM,
        f"Question: {question}\nReference answer: {ref}\nCandidate answer: {answer}",
        max_tokens=200,
    )
    return "correct" if '"correct"' in out.replace(" ", "") else "incorrect"


def main() -> None:
    spec = json.loads(QUESTIONS_PATH.read_text(encoding="utf-8"))
    jobs, tokens = [], {}
    for d in spec["documents"]:
        ctx = contexts(REPO_ROOT / d["path"])
        tokens[d["path"]] = {c: len(ENC.encode(t)) for c, t in ctx.items()}
        for q in d["questions"]:
            for model in ANSWER_MODELS:
                for cond in CONDITIONS:
                    jobs.append((d["path"], q, model, cond, ctx[cond]))

    def run(job):
        path, q, model, cond, ctx = job
        answer = chat(model, ANSWER_SYSTEM, f"Document:\n\n{ctx}\n\nQuestion: {q['q']}")
        verdict = judge(q["q"], q["ref"], answer)
        return {"doc": path, "id": q["id"], "location": q["location"], "model": model,
                "condition": cond, "answer": answer, "verdict": verdict}

    with ThreadPoolExecutor(max_workers=8) as pool:
        rows = list(pool.map(run, jobs))

    summary = defaultdict(lambda: [0, 0])
    for r in rows:
        for key in (("all", r["condition"]), (r["location"], r["condition"]),
                    (r["model"], r["condition"])):
            summary[key][1] += 1
            summary[key][0] += r["verdict"] == "correct"
    table = {f"{k[0]} | {k[1]}": {"correct": v[0], "total": v[1]} for k, v in sorted(summary.items())}

    RESULTS_PATH.write_text(json.dumps({
        "answer_models": ANSWER_MODELS,
        "judge_model": JUDGE_MODEL,
        "temperature": 0,
        "context_tokens_cl100k": tokens,
        "summary": table,
        "rows": rows,
    }, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    for k, v in table.items():
        print(f"{k:45s} {v['correct']:3d}/{v['total']:3d}")


if __name__ == "__main__":
    main()
