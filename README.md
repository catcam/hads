# HADS — Human-AI Document Standard

[![HADS](https://img.shields.io/badge/HADS-1.0.0-4A90E2?style=for-the-badge&logo=markdown&logoColor=white)](https://github.com/catcam/hads)
[![Validate](https://img.shields.io/badge/validate-hads--action-brightgreen?style=for-the-badge&logo=github-actions&logoColor=white)](https://github.com/catcam/hads-action)
[![License](https://img.shields.io/github/license/catcam/hads?style=for-the-badge)](LICENSE)

**Version 1.0.0** · MIT License · Open Standard

📖 **[Read the article on Medium](https://medium.com/@catcam_46604/ai-is-now-the-primary-reader-of-your-docs-nobody-told-your-docs-5f7103ea3281)** — *AI Is Now the Primary Reader of Your Docs. Nobody Told Your Docs.*
📚 **[Full documentation](https://catcam.github.io/hads/)** — specification, writing guide, examples, ecosystem
📄 **[Position paper](https://doi.org/10.5281/zenodo.19019718)** — DOI (all versions): 10.5281/zenodo.19019718 · v1.2.0: [10.5281/zenodo.25820343](https://doi.org/10.5281/zenodo.25820343)
👤 **Author**: Nikša Barlović — [ORCID: 0009-0004-7421-0913](https://orcid.org/0009-0004-7421-0913)

---

## What is HADS?

HADS is a lightweight convention for writing technical documentation that works equally well for humans and AI language models — with AI as the primary consumer.

It is not a new file format. It is a set of tagging and structural rules applied to standard Markdown. Any editor renders it. Any AI reads it. No tooling required.

---

## Why does this exist?

Technical documentation is increasingly read by AI models before humans ever see it. Models are used to look up APIs, understand file formats, debug errors, generate code. But documentation is written for humans — verbose, contextual, narrative.

This creates waste:
- AI consumes thousands of tokens to extract a handful of facts
- Smaller / local models lose context and hallucinate
- Humans still need the context that AI wants to skip

HADS solves this by separating signal from context — in the same document, without duplication.

---

## Core idea

Every block in a HADS document is tagged with its intended reader:

| Tag | Meaning | Primary reader |
|-----|---------|----------------|
| `[SPEC]` | Machine-readable fact. Terse. Authoritative. | AI |
| `[NOTE]` | Human context — why, history, caveats, examples | Human |
| `[BUG]` | Verified failure mode + fix. Always authoritative. | Both |
| `[?]` | Unverified / inferred. Treat as hypothesis. | Both |

AI instruction at the top of every HADS document tells the model what to read and what to skip. This is the key innovation: **the document teaches the model how to read it.**

---

## Who benefits?

- **Small / local models** — can extract facts without reading everything
- **Large models** — spend fewer tokens, reduce hallucination risk
- **Developers** — write once, serves both audiences
- **Teams** — single source of truth, no separate "AI context" files
- **Open source projects** — documentation that AI coding assistants actually use correctly

---

## Before → After

Measured on the API reference example (`cl100k_base` tokens). AI loads only what it needs; the rest stays in the file for humans.

| | Full document | `[SPEC]` + `[BUG]` | `[SPEC]` only |
|--|--|--|--|
| Tokens loaded | 1,704 | 1,366 | 1,079 |
| Reduction | — | **19.8%** | 36.7% |
| What is left out | — | context and rationale (`[NOTE]`), unverified items (`[?]`) | also known bugs and workarounds |

Across the four examples the mean reduction is 12.2% for `[SPEC]`+`[BUG]` and 24.3% for `[SPEC]` only; in six months of real sessions, `[SPEC]`+`[BUG]` would have removed 21.5%. In a 30-question test with three models, answers found in `[SPEC]` and `[BUG]` blocks stayed fully accurate after extraction, while answers that live only in `[NOTE]` were lost, so agents should fetch `[NOTE]` on demand. Details: [paper, Section 3](paper.md#3-evaluation-and-analysis); scripts and data in [`benchmarks/`](benchmarks/).

---

## Quick example

```markdown
## Authentication

**[SPEC]**
- Method: Bearer token
- Header: `Authorization: Bearer <token>`
- Token expiry: 3600 seconds
- Refresh endpoint: `POST /auth/refresh`

**[NOTE]**
Tokens were originally session-based (pre-v2.0). If you see legacy docs
mentioning cookie auth, ignore them. The switch happened in 2022 when the
API went public. Refresh tokens do not expire but can be revoked.

**[BUG] Token silently rejected after password change**
Cause: All tokens invalidated on password change, no error returned.
Symptom: 401 with body `{"error": "invalid_token"}` — identical to expired token.
Fix: Re-authenticate and store new token. Check for 401 after any account operation.
```

An AI reading this extracts: method, header format, expiry, refresh endpoint — in one `[SPEC]` block. A human reads the `[NOTE]` and understands history and context. Both read the `[BUG]`.

---

## Repository structure

```
hads/
├── README.md          — this file
├── SPEC.md            — full formal specification
├── paper.md           — position paper (evaluation, field data, limits)
├── benchmarks/        — token and answer-quality benchmarks, questions, results
├── hads/              — reference parser and LangChain loader
├── validate.py        — validates a Markdown file against HADS spec
├── case-studies/
│   └── polymarket-bot.md     — production AI agent codebase (48% token reduction)
├── docs/examples/
│   ├── api-reference.md      — REST API documentation example
│   ├── file-format.md        — binary file format example
│   └── configuration.md     — configuration system example
└── LICENSE
```

---

## Case studies

Real-world measurements of HADS applied to production codebases:

- **[Polymarket trading bot](case-studies/polymarket-bot.md)** — 705-line `CLAUDE.md` for an autonomous trading agent. 48% of context was version history loaded on every session. Tagging saves ~39% per typical session.

---

## Getting started

1. Read [SPEC.md](SPEC.md) — the full standard (15 min)
2. Look at [docs/examples/](docs/examples/) — real documents in HADS format
3. Run the validator on your own docs: `python validate.py your-doc.md`

---

## What it saves

Savings scale linearly: **tokens saved/day = reads per day × document size × reduction**. The reduction is the only measured part: 12.2% (example corpus) to 21.5% (real sessions) for `[SPEC]`+`[BUG]` reading.

Example: a 10-developer team whose agents read a 5,000-token doc 50 times per developer per day saves about 0.5M tokens/day, roughly $590/year at an illustrative $3 per million input tokens.

The money is modest. The real benefit is context budget: in long agent sessions every token of documentation competes with code and conversation for the same window. See the [Polymarket case study](case-studies/polymarket-bot.md) (48% of context was version history).

Savings only happen when the tool actually extracts the selected blocks; a model handed the whole file still reads every token. Limits and assumptions: [paper, Section 4](paper.md#4-cost-model-and-limits-of-the-estimate).

---

## CI Integration

Add HADS validation to any repository:

```yaml
# .github/workflows/hads.yml
name: HADS Validation
on: [push, pull_request]
jobs:
  validate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: catcam/hads-action@v1
```

---

## Ecosystem

**[hads-action](https://github.com/catcam/hads-action)** — GitHub Action for CI validation. Add HADS checks to any repo in 3 lines of YAML.

**[hads-skills](https://github.com/catcam/hads-skills)** — AI skills for converting documents to HADS format. Works with Claude Code, any model via system prompt, or zero-setup paste-and-run.

---

## Contributing

HADS is an open standard. Contributions welcome:
- New block types (open an issue first)
- Additional examples
- Validator improvements
- Ports of the validator to other languages

Please read SPEC.md before contributing — especially the design principles section.

---

## License

MIT. Use freely, commercially or otherwise. Attribution appreciated but not required.

---

*HADS exists because documentation should serve everyone who reads it — human or machine.*