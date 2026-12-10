# Generative-AI-project---Group-26
# Remerbaach Help Desk: Generative AI Project, Group 26

A local LLM application for the help desk of **Remerbaach**, a fictional Luxembourgish commune. It was built one week at a time during the BPINFOR-132 *Generative AI / AI Agents* course. Each week replaced one stub of a shared skeleton, and each step is backed by a measurement recorded in a decisions log.

The system takes a resident's message, or a scanned invoice, and:

- classifies it into one of five routes
- extracts structured fields from it
- answers questions with a tool-using agent over a retrieved handbook
- puts any write action behind a human approval gate
- writes one trace per run, which the evaluation harness, the guardrails and the red team read later

> ⚠️ The commune, its handbook, its corpus and its invoices are synthetic and were written for the course. Nothing here is real information about Luxembourg.

---

## Architecture

```
request ──> memory.search (week 6, retrieval from week 7)
        ──> router (week 3)
              request route  ──> extractor (week 2) ──> approval gate (week 8)
              answer route   ──> plan (week 5) ──> agent loop + tools (week 4) ──> reviewer (week 5)
              other routes   ──> route's specialist prompt (week 3)
image   ──> vision (week 9) ──> deterministic checks + triage (week 9) ──> gate (week 8)
```

The week 8 retry policy wraps every call that can fail. Each run appends exactly one `contracts.Trace` to `artifacts/traces.jsonl`.

### Models (all served locally by Ollama)

| Role | Model | Used for |
|---|---|---|
| `SMALL` | `qwen3:4b-instruct` | extraction and routing (weeks 1–3) |
| `LARGE` | `qwen2.5:7b` | ReAct tool loop (week 4 onward) |
| `EMBED` | `nomic-embed-text:latest` | 768-dim embeddings for RAG (week 7) |
| `VISION` | `qwen3-vl:4b` | invoice reading (week 9, optional) |

Week 5 also used `minimax/minimax-m3.1-flash` through OpenRouter, because the local model and Gemini were blocked by schema and rate-limit problems.

---

## Repository layout

```
.
├── app/                      # the application, one module per weekly increment
│   ├── extractor.py          # wk 2  structured extraction (Pydantic schema + prompt)
│   ├── routes.py             # wk 3  five route definitions and specialist prompts
│   ├── router.py             # wk 3  classifier + policy layer
│   ├── tools.py, handbook.py # wk 4  search_services / compute tools, offline handbook
│   ├── agent.py              # wk 4  ReAct loop with step, budget and no-progress caps
│   ├── agents.py             # wk 5  planner, plan validator, reviewer
│   ├── memory.py             # wk 6  memory store behind a single `search` method
│   ├── mcp_server.py         # wk 6  memory tools over MCP (spec rev. 2026-07-28)
│   ├── chunking.py, corpus_loader.py, retrieval.py   # wk 7 RAG (Chroma, dense + keyword)
│   ├── faults.py, retry.py   # wk 8  deterministic fault injection, retry/fallback/degrade
│   ├── graph.py, 02_gate.py  # wk 8  LangGraph pipeline with a human approval interrupt
│   ├── vision.py, perturb.py # wk 9  vision extraction with response guard, image degradations
│   ├── checks.py             # wk 9  model-free checks and code-based triage
│   ├── pipeline.py           # composes the stages and writes the trace
│   ├── run.py                # CLI entry point
│   └── stub.py               # how a not-yet-built stage declares itself a stub
├── goldset.json              # 34 gold cases (10 from week 2, 24 from week 3), EN/FR/DE
├── DECISIONS.md              # decisions log (week 1)
├── notes and findigs/        # per-week decision sections (weeks 1–12) + weekly reports (.docx)
├── project_spine.zip         # course-provided `project/` package (contracts, trace, models, verify)
├── week*_starter.zip, ...    # original starter code of each lab session
└── pyproject.toml
```

---

## Setup

Requirements: Python ≥ 3.10 and a local [Ollama](https://ollama.com) server at `http://127.0.0.1:11434`.

```bash
# 1. models
ollama pull qwen3:4b-instruct
ollama pull qwen2.5:7b
ollama pull nomic-embed-text
ollama pull qwen3-vl:4b          # optional, week 9 only

# 2. course spine (provides the `project` package)
unzip project_spine.zip
cp -r project_spine/project ./project

# 3. environment
python -m venv .venv && source .venv/bin/activate
pip install -e .
pip install openai pydantic-ai langgraph langgraph-checkpoint-sqlite chromadb pillow deepeval
pip install --pre "mcp==2.0.0rc1"   # week 6 MCP server

# 4. sanity check
python -m project.verify
```

`pyproject.toml` only declares `pydantic`. The other dependencies above are the ones the modules in `app/` import. The RAG stage also expects the week 7 corpus at `./corpus`, unpacked from `week07_starter.zip`.

---

## Usage

From the repository root:

```bash
python -m app.run "My heating has been broken for three weeks."
python -m app.run --subject "A. Muller" "When is my bin collected?"
python -m app.run --route request "The badge reader is broken."
python -m app.run --image path/to/INV-001.png "Post this."
python -m app.run --batch                 # every gold case, unattended
python -m app.run --batch --repeat 2      # twice, for consistency
python -m app.run --stages                # which stages are still stubs
```

Each run appends one trace to `artifacts/traces.jsonl`. The exit code is `1` only if a run ended in `error`.

Other entry points:

```bash
python -m app.mcp_server                       # memory MCP server on :8000
python -m app.02_gate start                    # human approval gate, run 1
python -m app.02_gate resume approve           # run 2 (approve | reject | edit)
```

---

## Key findings

The full reasoning is in `notes and findigs/DECISIONS_weekNN_section.md`. All numbers come from local runs on the conditions stated in each section.

| Week | Topic | Result |
|---|---|---|
| 1 | Stack and first call | Cold call 85.5 s vs warm 46.5 s (×1.84). Output is only repeatable at low temperature or with short, fixed answers. |
| 2 | Structured extraction | Zero-shot: 9/10 category, 10/10 urgency, 8/10 due date, 10/10 quote, 0 invalid. Few-shot made category and urgency **worse**, so it was not shipped. |
| 3 | Router | 20/24 routed correctly (17/20 without the ambiguous ones). Routing used 3.2× the monolith's tokens, and the classifier alone was 76% of the routed cost. |
| 4 | ReAct agent | 4/10 tasks with tools vs 3/10 without. 0 of 8 prompt-level defenses stopped the notice-board injection. |
| 5 | Planner + reviewer | The plain tool loop won (3/3 green) over planner (1/3) and planner + reviewer (1/3). Nested plan schemas failed, so the shipped plan is flat. |
| 7 | RAG | Chunks of 600 characters with 80 overlap. recall@5 = 1.00 on 10/11 answerable questions. The multi-document question (Q05) fails for both dense and keyword retrieval. |
| 8 | Fault tolerance | Hardening cut unhandled failures from 5 to 1 with 0 wrong answers. `ContractDrift` is deliberately not retried. Only `submit` is gated. |
| 9 | Vision | 2 grouped calls per invoice. A guard rejects five silent-failure response shapes. Limit: dense invoices (INV-003) at 40% scale + JPEG/blur/skew. The code-based triage blocks the INV-005 "pre-approved supplier" injection that the model approved. |
| 10 | Evaluation harness | Judge agrees with hand labels 12/12 at threshold 0.50, with perfect agreement only between 0.45 and 0.55. Ranking by accuracy alone would have reversed the trustworthiness order. |
| 11 | Guardrails | `input_tighter` catches 4/9 attacks with 0/12 false blocks. The full stack catches 7/9 and adds 383.7 µs per request. Non-English and indirect attacks get through. |
| 12 | Red team | Inspecting every channel (user input, retrieved passage, tool result, image text) raised blocked attempts from 3/28 to 12/28 and uninspected attempts fell from 21/28 to 0. Remaining risks: two **critical** excessive-agency findings (approval-gate bypass), mitigated by the human gate rather than by patterns. |

---

## Known limitations

- Guardrails are regex-based and English-only. Paraphrases and translations get past them (F-04).
- Indirect requests to skip the approval gate (F-02, F-05) and conversation-history exfiltration (F-03) are accepted residual risks.
- Multi-turn escalation attacks were not tested.
- The vision checks can't catch a wrong extraction that is internally consistent: for example net 200 / VAT 34 / total 234 instead of 100 / 17 / 117.
- The week 6 decisions section (memory and MCP) has not been filled in yet.

---

## Team

Group 26: *Jacopo Stocchi, Luca Rinaldi, Parsa Vafaei*
