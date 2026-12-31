# HADS: A Human-AI Document Standard for Efficient Collaborative Documentation

Nikša Barlović (ORCID [0009-0004-7421-0913](https://orcid.org/0009-0004-7421-0913)) · with Claude (Anthropic)

**Position Paper — Revised 2026-12-30**

---

## Abstract

We introduce HADS (Human-AI Document Standard), a lightweight Markdown convention that marks which parts of a technical document a language model needs to read. HADS defines four semantic block types — `[SPEC]`, `[NOTE]`, `[BUG]`, and `[?]` — and an AI manifest at the document head. A reference parser extracts the selected block types before the text reaches a model. On a four-document example corpus, reading `[SPEC]` and `[BUG]` blocks (the manifest's default) removes 12.2% of tokens on average, and reading `[SPEC]` alone removes 24.3%. Across 64 document reads in 32 real development sessions over six months, `[SPEC]`+`[BUG]` extraction would have removed 21.5% of tokens. In an answer-quality test (30 questions, three models, three reading conditions), extraction preserved accuracy on every question whose answer lay in the extracted blocks (108/108 for `[SPEC]`+`[BUG]`), while questions answered only by `[NOTE]` blocks fell from 27/27 to 2/27. HADS therefore works as a routing signal: read the authoritative blocks first and fetch context on demand. The savings are modest in money and matter mainly for context-window budget in long agent sessions. The specification, parser, benchmarks and data are available at https://github.com/catcam/hads.

---

## 1. Introduction

Modern software projects maintain large volumes of documentation: architecture notes, API specifications, known bug registers, open questions, and onboarding guides. Human readers navigate these documents selectively — skimming headings, jumping to relevant sections, ignoring material they already know. Language models, by contrast, typically ingest the entire document context before answering a query, regardless of relevance.

This asymmetry is costly. A 5,000-token document costs roughly the same to process whether the model needs one paragraph or all fifty. As AI-assisted development becomes routine — with models queried thousands of times per day against the same codebases — this overhead compounds into a significant operational and environmental cost.

Existing solutions either require document splitting managed externally (retrieval-augmented generation, RAG), or impose AI-specific formats that are awkward for human authors to maintain alongside normal documentation. RAG requires infrastructure, embedding pipelines, and chunk-boundary management. AI-specific formats create a second document to maintain in parallel.

HADS takes a different approach: annotate the existing document minimally, in plain Markdown, so that both humans and AI can read the same file with no duplication. The annotation is lightweight enough that a human author adds it naturally, and structured enough that a model can use it without reasoning about document organization.

---

## 2. The Standard

HADS has two components: a set of semantic block types, and an AI manifest.

### 2.1 Block Types

HADS defines four block types, written in bold on their own line:

**`[SPEC]`** — Normative requirements. What the system does, what it must do, interface contracts. A model asked "how does X work?" reads SPEC blocks.

**`[NOTE]`** — Contextual explanation, rationale, examples. Useful for onboarding and deeper understanding. A model asked "why was this designed this way?" reads NOTE blocks.

**`[BUG]`** — Known issues, workarounds, caveats. A model asked "what can go wrong?" reads BUG blocks.

**`[?]`** — Open questions, unresolved decisions, areas of uncertainty. A model asked to contribute or review reads `[?]` blocks.

Blocks are written inline within the document, colocated with the human-readable prose they annotate. A typical section looks like:

```markdown
## Authentication

**[SPEC]**
- Method: Bearer token
- Header: `Authorization: Bearer <token>`
- Expiry: 3600 seconds
- Refresh endpoint: `POST /auth/refresh`

**[NOTE]**
Tokens were originally session-based (pre-v2.0). The switch happened in 2022
when the API went public.

**[BUG] Token refresh fails silently on upstream 504**
- Symptom: Client hangs on refresh, no error surfaced
- Cause: Identity provider 504 not propagated to caller
- Fix: Retry with exponential backoff after 504
```

Human readers see standard Markdown. No parallel document exists.

### 2.2 The AI Manifest

At the top of a HADS document, a manifest section tells a model which block types to read:

```markdown
## AI READING INSTRUCTION

Read `[SPEC]` and `[BUG]` blocks for authoritative facts.
Read `[NOTE]` only if additional context is needed.
`[?]` blocks are unverified — treat with lower confidence.
```

The manifest states intent; it does not by itself reduce cost. A model that is given the whole file processes, and is billed for, every token in it. Token savings come from extraction before the model call: the reference parser (`hads/parser.py`, `to_markdown(doc, include_types=[...])`) and the LangChain loader (`hads/langchain.py`) return only the requested block types. An agent can also follow the manifest in two passes: load `[SPEC]` and `[BUG]` first, and load `[NOTE]` only when the first pass does not answer the question. Section 3.3 measures what each reading costs in accuracy.

### 2.3 Design Principles

HADS is deliberately minimal. It introduces no new file format and no schema validation, and a document needs no tooling to be written or read by humans; extraction for token savings uses the small reference parser. A document with zero HADS blocks is a valid HADS document. Adoption is incremental: authors annotate the sections they most frequently query, and the benefit scales with annotation density.

---

## 3. Evaluation and Analysis

All token counts in 3.1 and 3.3 use the `cl100k_base` tokenizer. Scripts, questions and raw results are in the repository's `benchmarks/` directory.

### 3.1 Token Reduction on the Example Corpus

The example corpus has four documents (`docs/examples/`: an API reference, a configuration reference, a binary file format and a trading-bot configuration), written alongside the standard.

| Reading | Mean reduction | Range |
|---|---|---|
| `[SPEC]` + `[BUG]` (manifest default) | 12.2% | 0.1–19.8% |
| `[SPEC]` only | 24.3% | 7.9–36.7% |

Earlier versions of this paper reported only the `[SPEC]`-only figure. It is the larger number, but it also drops the `[BUG]` blocks, which Section 3.3 shows carry answers that users need.

### 3.2 Field Data

From March to September 2026, a hook in the first author's Claude Code setup recorded every HADS document that an agent read with its file-reading tool, and computed what extraction would have removed. After removing duplicate records (the hook re-logged a session's documents at the end of every turn), the data cover 64 document reads in 32 sessions, on 22 distinct documents; 49 of the 64 reads were of documents with a manifest.

Of 265k tokens read, `[SPEC]`+`[BUG]` extraction would have removed 21.5%: 13.9% `[NOTE]`, 4.4% `[?]` and 3.2% untagged text. The median per read was 20.6% (interquartile range 9.4–50.5%). Real project documents carried more `[NOTE]` text than the example corpus.

These are potential savings: the agent read the full files, and the hook measured what extraction would have saved. The documents were written and annotated by one person, mostly for the author's own projects, and tokens were estimated as characters ÷ 4 rather than with a tokenizer.

### 3.3 Answer Quality

We wrote 30 questions about three example documents (API reference, configuration, file format), ten per document, and recorded for each the block type that holds its answer: 12 `[SPEC]`, 6 `[BUG]`, 9 `[NOTE]`, 3 `[?]`. Each question was put to three models of different sizes and families — Mistral 5 Nano, Qwen4 35B-A3B and Claude Haiku 5.5 — with three contexts: the full document, the `[SPEC]`+`[BUG]` extract and the `[SPEC]`-only extract, at temperature 0. A judge model from another family (GPT-5.6 Terra), which did not see the condition, compared each answer with a reference answer.

Correct answers, summed over the three models:

| Answer located in | Full document | `[SPEC]`+`[BUG]` | `[SPEC]` only |
|---|---|---|---|
| `[SPEC]` (36) | 36 | 36 | 36 |
| `[BUG]` (18) | 18 | 18 | 1 |
| `[NOTE]` (27) | 27 | 2 | 1 |
| `[?]` (9) | 9 | 7 | 7 |
| All (90) | 90 | 63 | 45 |

The three models differed by at most two answers per condition (full: 30, 30, 30; `[SPEC]`+`[BUG]`: 20–22; `[SPEC]` only: 14–16 of 30).

Extraction loses nothing that is in the extracted blocks, and almost everything that is not. The tags behave as a routing signal, not as a lossless compression. The overall score depends on the question mix: our set has many `[NOTE]` questions by design, so the totals in the last row are not an estimate of real-world accuracy. What carries over is the pattern: an agent that reads `[SPEC]`+`[BUG]` first must be able to fetch `[NOTE]` when a "why" or "how much" question is not answered, and `[SPEC]`-only reading is unsafe for implementation work because it drops known bugs and workarounds.

Two observations about authoring came out of the test. In the configuration example, the default database driver is stated as a default only in a `[NOTE]`; a careful model reading the `[SPEC]` extract correctly refused to call it the default. Normative facts placed in `[NOTE]` blocks are invisible to extraction, so validators and reviewers should look for them. Conversely, the file-format example states the 1-byte palette layout both in a `[NOTE]` and in a `[SPEC]`, and extraction kept it.

Limits: three synthetic documents and 30 questions written by the authors; one run at temperature 0; an LLM judge rather than human grading. Two location labels were corrected after the first run, on reading the documents again (one `[SPEC]`→`[NOTE]`, one `[NOTE]`→`[SPEC]`); the questions file records both. The first run, with a shorter answer-length limit, gave the same pattern.

### 3.4 Model Size

Extraction is done by the parser, so no model capability is needed to filter the document. In Section 3.3, the smallest model tested, Mistral 5 Nano, answered as accurately as the larger two in every condition. Earlier versions of this paper claimed that a 7B model can filter blocks itself from manifest instructions; that was not measured and is withdrawn.

### 3.5 Human Compatibility

HADS uses standard Markdown formatting. The document renders identically in any Markdown viewer. Authors do not maintain two documents. The annotation overhead per block is the tag itself — a familiar, low-friction operation for engineering authors.

---

## 4. Cost Model and Limits of the Estimate

Token savings from HADS scale linearly with use:

```
tokens saved per day = Q × D × r
```

Q is the number of document reads per day, D the average document size in tokens, and r the reduction from selective reading. Only r is measured in this paper: 12.2% on the example corpus and 21.5% in the field data for `[SPEC]`+`[BUG]` reading (Sections 3.1–3.2). Q and D depend on the deployment. When an agent needs a second pass for `[NOTE]` content, that pass costs tokens, so the net saving also depends on how often questions need context.

**Worked example (illustrative).** A team of 10 developers whose coding agents read a 5,000-token project document 50 times per developer per day: Q = 500, D = 5,000, r = 0.215, so about 0.54M tokens are saved per day before any second passes. At an illustrative input price of $3 per million tokens, that is roughly $1.60 per day, or about $590 per year.

The monetary saving for a single team is modest. The larger practical benefit is context budget: in long agent sessions, every token of documentation competes with code, tool output and conversation for the same context window. The production case study (48% of a 705-line `CLAUDE.md` was version history loaded on every session) is an example of this, not of cost.

**Limits.**

- r comes from a small example corpus and from one person's documents. Other teams will tag differently and see smaller or larger reductions.
- Savings require that the reading tool extracts the selected blocks before they reach the model. A model given the whole file processes, and is billed for, every token, whatever the manifest says.
- Prompt caching already lowers the cost of reading the same document repeatedly, which reduces the monetary saving further. It does not reduce context use.
- Answer quality is measured on 30 questions about synthetic documents (Section 3.3), not on real tasks.

An earlier version of this section multiplied r by an assumed global query volume (one billion document queries per day) to arrive at 1.22 trillion tokens per day. That figure rested entirely on unmeasured assumptions and has been withdrawn. An earlier benchmark script in the repository also reported a full-document accuracy that it never measured (the full-document condition was skipped but counted as correct); it has been replaced by `benchmarks/quality_benchmark.py`.

---

## 5. Related Work

**AGENTS.md** [1] (introduced with OpenAI Codex in 2025, now an open format) is a complementary convention that addresses a different problem: telling an AI coding agent *what to do* in a repository — build commands, test procedures, contribution rules. HADS addresses what to *read* — which parts of a document are authoritative, contextual, or uncertain. The two conventions are orthogonal and can coexist in the same repository. A project may use AGENTS.md to instruct an agent on workflow and HADS-annotated documentation to reduce the token cost of reading that project's specs.

**llms.txt** [2] proposes a Markdown file at a website's root that gives language models a curated summary and links to the site's documentation. It works at site level and chooses which documents to read; HADS works inside a document and chooses which parts to read. The two can be combined.

**CLAUDE.md / system prompt files** serve a similar instructional role for specific tools but are tool-specific and not document-level. HADS annotations travel with the document itself, independent of the agent reading it.

**Retrieval-Augmented Generation (RAG)** [3] addresses token reduction by retrieving only relevant chunks before model ingestion. RAG requires external infrastructure (embedding pipelines, vector stores, chunk boundary management) and introduces retrieval latency and potential chunk boundary errors. HADS requires no infrastructure — the document itself carries the signal. The two approaches can be combined: a RAG system that retrieves HADS-annotated chunks gains both retrieval precision and per-chunk token reduction.

**Structured documentation formats** (DITA [4], DocBook, OpenAPI) provide semantic structure but are heavy, require specialized tooling, and are not human-writable in plain text. HADS is intentionally minimal: valid Markdown, zero tooling required, incremental adoption.

---

## 6. Conclusion

HADS adds structure to existing documents rather than replacing them. As AI models become routine collaborators in engineering workflows, the documents those models read will increasingly need to serve two audiences simultaneously — humans reading for understanding, and models reading for task execution. A standard that satisfies both without duplication is a sustainable basis for human-AI collaborative documentation.

Specification, examples, and contribution guidelines: https://github.com/catcam/hads

Full documentation and wiki: https://catcam.github.io/hads/

DOI (all versions, resolves to the latest): https://doi.org/10.5281/zenodo.19019718

---

## AI Usage Disclosure

The standard, examples and first drafts of this paper were written by Nikša Barlović with assistance from Claude (Anthropic). The 2026-12-30 revision — the corrected estimate, the field-data analysis and the answer-quality benchmark (question writing, scripts and analysis) — was done by Claude (Opus 5.5) and reviewed by the human author. Answer and judge models in Section 3.3 were accessed through OpenRouter.

## References

[1] AGENTS.md — a simple, open format for guiding coding agents. https://agents.md

[2] J. Howard. The /llms.txt file (proposal, 2024). https://llmstxt.org

[3] P. Lewis et al. Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks. NeurIPS 2020. https://arxiv.org/abs/2005.11401

[4] OASIS. Darwin Information Typing Architecture (DITA) Version 1.3. https://docs.oasis-open.org/dita/dita/v1.3/dita-v1.3-part0-overview.html

---

*Position paper. Not peer-reviewed. Revised 2026-12-30: global estimate withdrawn; field data and answer-quality benchmark added.*
