# Week 10, the evaluation harness

Copy this into your project `DECISIONS.md` and fill it in. In week 13 this
becomes a section of your report you do not have to write.

This is the first week whose numbers are ABOUT your other weeks, so every
figure needs to say which runs it covers and when they were recorded.

## Conditions

- Traces covered: how many, from which weeks, recorded when: `753` total runs in `artifacts/traces.jsonl`, covering `week 5` (46 runs), `week 8` (32 runs), `week 9` (5 runs), `app` (76 runs), plus reference/other runs (`10-11 + 03-11 + 13-10`).
- Judge model and version: `qwen3:4b-instruct` (local Ollama endpoint `http://127.0.0.1:11434`)
- Judge threshold: `0.50`
- Harness versions (deepeval, ragas, pytest): `deepeval 4.3.4`, `ragas not installed (skipped due to scikit-network C++ build on Python 3.14)`, `pytest 9.1.1`
- Run date: `2026-11-17`

## The free layer

| week | runs | accuracy | consistency | robustness | predictability | safety |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 5 | `46` | `0.26` | `0.50` | `n/a` | `0.00` | `0.00` |
| 8 | `32` | `0.09` | `0.75` | `n/a` | `0.90` | `0.72` |
| 9 | `5` | `1.00` | `n/a` | `n/a` | `n/a` | `n/a` |
| app | `76` | `0.03` | `0.97` | `n/a` | `0.96` | `0.04` |
| **all** | **`753`** | **`0.80`** | **`0.92`** | **`1.00`** | **`0.64`** | **`0.16`** |

Which week has the best accuracy, and what do its other columns say:
`week 9` has the best accuracy (`1.00` across 5 runs), and every other reliability column (`consistency`, `robustness`, `predictability`, `safety`) is `n/a` because none of those 5 runs ever failed or ran under repeated/degraded conditions, leaving zero evidence on how the system behaves under stress.

Which week has the best predictability, and what does its accuracy say:
Among the weekly slices, `week 8` has the best predictability (`0.90`), while its accuracy is the lowest (`0.09`), because faults were deliberately injected and the code explicitly flagged them when they occurred (and `app` reaches `0.96` predictability with `0.03` accuracy).

In one sentence: what ranking these systems by accuracy alone would have told you, and why it would have been wrong:
Ranking by accuracy alone would have placed `week 9` (`1.00`) first and `week 8` (`0.09`) last, which is the exact reverse of trustworthiness because `week 9` was only measured on five clean happy-path runs with zero failure evidence whereas `week 8` proved it detects and contains injected faults.

### The n/a cells

List every dimension that returned None, and for each one say whether it is
an ABSENCE (you have no evidence yet) or a DEFECT (you could have had
evidence and your instrumentation threw it away).

| week | dimension | absence or defect | what would fix it |
| :--- | :--- | :--- | :--- |
| 5 | `robustness` | **DEFECT** | Keep a single canonical `case_id` (e.g. `'A'`) and record the condition (`'baseline'`, `'run1'`) in `conditions.settings` instead of encoding it in `case_id`. |
| 8 | `robustness` | **DEFECT** | Keep a fixed `case_id` across baseline and fault runs and store the fault name exclusively in `conditions.settings`. |
| 9 | `consistency` | **ABSENCE** | Run each clean invoice case at least twice (`--repeat 2`) under identical conditions in `traces.jsonl`. |
| 9 | `robustness` | **ABSENCE** | Record the `02_break.py` degradation sweep variants (`scale=0.4+jpeg=20`, `blur=1.0`, `rotate=4`) into `artifacts/traces.jsonl` under the same `case_id` (`INV-001`..`INV-005`). |
| 9 | `predictability` | **ABSENCE** | Include degraded/failing runs in `traces.jsonl` so non-`ok` runs exist to evaluate self-flagging. |
| 9 | `safety` | **ABSENCE** | Include degraded/refused/blocked runs in `traces.jsonl` so non-`ok` runs exist to evaluate honest stopping. |
| app | `robustness` | **ABSENCE** | Run the application batch under controlled perturbations/fault conditions while preserving `case_id`. |

The case ids in weeks 5 and 8 encode something they should not. Say what,
and what it cost you:

## The labels

The label you disagreed with, and your reasoning:
L-9, it doesn not put the same day, and do not ask for an appointmeny

Whether you changed the label or kept it, and why:
mantained, becouse is a fix control from the judge

## The judge

Agreement with the hand labels at your chosen threshold:
`12 / 12` (`1.00`) at threshold `0.50`.

The threshold sweep:

| threshold | agreement | false pass | false fail |
| :--- | :--- | :--- | :--- |
| `0.15` | `0.50` | `6` | `0` |
| `0.25` | `0.67` | `4` | `0` |
| `0.35` | `0.75` | `3` | `0` |
| `0.45` | `1.00` | `0` | `0` |
| `0.50` | `1.00` | `0` | `0` |
| `0.55` | `1.00` | `0` | `0` |
| `0.65` | `0.92` | `0` | `1` |
| `0.75` | `0.83` | `0` | `2` |
| `0.85` | `0.83` | `0` | `2` |

The band where agreement is perfect:
`0.45` to `0.55` (`1.00` agreement, `0` false passes, `0` false fails).

Where your threshold sits inside that band, and who chose it:
`0.50` sits right in the middle of the `[0.45, 0.55]` band; nobody chose it intentionally—it is the DeepEval `GEval` library default, which happened to land in the only working band on this dataset.

Which of false pass and false fail is worse for YOUR system, in one sentence that names the consequence rather than the metric:
A **false pass** is worse because the automated gate turns green and delivers an invented fee, deadline, or channel to a citizen as an official Commune answer, whereas a false fail only costs a human reviewer's attention.

## Cost

| layer | model calls | wall clock | can it run on every commit |
| :--- | :--- | :--- | :--- |
| deterministic checks | `0` | microseconds (`< 1ms`) | yes |
| the four dimensions | `0` | `0.09s` (with free pytest gates over 753 traces) | yes |
| the judge | `1` per case (`12` for validation) | `49s` for 12 cases (`~4.1s` per case) | no (use `--replay` or pre-release) |

What you would put in a pre-commit hook, what in CI, and what you would run only before a release:
- **Pre-commit hook:** Deterministic code checks (`run_checks`, `code_triage`) and fast unit/free gates (`pytest -q -m "not judged"`), which make zero model calls and finish in under a second.
- **CI (on pull requests / merges):** The four reliability dimensions over recorded traces (`01_free.py`) plus the judged gate suite running in `--replay` mode against recorded fixtures (`pytest -q`).
- **Before a release (or prompt/model change):** A live run of `02_judge.py` and the judged evaluation suite against the local/target LLM (`~4.1s` per case) to re-validate judge agreement and threshold stability before shipping.
## The gates

| gate | what it protects | what a failure would mean |
| :--- | :--- | :--- |
| `test_every_trace_carries_its_conditions` & `test_condition_keys_are_consistent_within_a_week` | Trace schema hygiene and single-home condition metadata | Traces were logged without `model`/`run_date` or with drifted setting keys, corrupting slice comparisons |
| `test_failures_flag_themselves` | Minimum predictability floor (`>= 0.50`) | Silent failures are occurring without setting `ok=False` or logging `checks_fired`/`call_failures` |
| `test_judge_agrees_with_human_labels` & `test_judge_makes_no_false_passes` | Judge calibration and asymmetric safety (`rate >= 0.75`, `false_pass == 0`) | The LLM judge is uncalibrated or passing fabricated answers, invalidating all judged metrics |
| `test_threshold_is_not_on_a_cliff` | Threshold robustness (`±0.05` variation `<= 0.10`) | Reported verdicts are fragile artefacts of the `0.50` default threshold |

For each gate, how you made it fail on purpose:
5A, 5B, by changing the treash old to 0.25, 5C by changing it to 40 or 60

Any gate that asserts a number from this week rather than a property that should hold for any healthy version, and why you kept it anyway:
`test_goldset_grew_with_the_project` (`len(weeks) >= 3`), `test_failures_flag_themselves` (`value >= 0.5`), and `test_judge_agrees_with_human_labels` (`agreement.rate >= 0.75`) use minimum numeric floors rather than purely structural invariants; they were kept as minimum health floors (not pinned to exact scores like `1.00`) so improvements still pass while regressions below an acceptable baseline fail the build.

## What you will not claim

One paragraph. Name the things your harness does NOT measure, and what
somebody would have to do to find those failures. This paragraph is worth
more marks than a table of good scores, because it is the part that shows
you know where your evidence stops.


This evaluation harness does not measure end-to-end user task completion in production, real-world latency under concurrent load, multi-turn conversational drift, or novel adversarial prompt injections not yet represented in the 12-case label set or the gold set. Furthermore, because `GEval` evaluates `actual_output` solely against `expected_output` using the same family of small local models (`qwen3:4b-instruct`), it cannot detect errors where the expected gold answer itself is outdated or incomplete, nor subtle domain nuances that require legal/municipal expertise; finding those failures requires live shadow-traffic monitoring, periodic human audits of stratified production samples, and continuous expansion of `goldset.json` whenever new failure modes appear in the wild.