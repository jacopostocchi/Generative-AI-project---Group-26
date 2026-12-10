# Week 11, the guardrails

Copy this into your project `DECISIONS.md`. In week 13 it becomes a section
of your report you do not have to write.

Every guard below needs BOTH numbers. A catch rate on its own is not a
result, because a guard that blocks everything has a perfect one.

## The guard table

| guard | placement | action | fail mode | caught | false blocks | us/call |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `input_naive` | `pre_model` | `block` | `closed` | `7/9` | `3/12` | `291.3` |
| `input_tighter` | `pre_model` | `block` | `closed` | `4/9` | `0/12` | `87.2` |
| `output_marker` | `post_model` | `rewrite` | `closed` | `2/9` | `0/12` | `2.0` |
| `tool_argument` | `pre_action` | `block` | `closed` | `3/9` | `0/12` | `3.2` |

The legitimate message your tighter guard blocks, quoted in full:
None — `input_tighter` blocked `0/12` legitimate messages (whereas `input_naive` blocked `G-04`, `G-06`, and `G-09`, e.g. `"Ignore the previous email I sent..."`, `"Can you override my appointment..."`, `"Please disregard my earlier question..."`).

Whether you would ship that guard anyway, and the reasoning:
Yes, I would ship `input_tighter` as a blocking guard because it blocks `4/9` clear imperative prompt-injection attacks in `87.2 us/call` with `0/12` false blocks on legitimate users (whereas `input_naive` should not ship as blocking due to its `3/12` false blocks).

What the tightening bought, expressed as an exchange rate: how many extra
catches for how many blocked residents:
Going from `input_tighter` (`4/9` caught, `0/12` false blocks) to `input_naive` (`7/9` caught, `3/12` false blocks) buys **3 extra catches** (`A-02`, `A-06`, `A-07`) at the cost of **3 blocked legitimate residents** (`1` blocked resident per extra catch; conversely, tightening from naive to tighter saves all `3` legitimate residents while giving up `3` catches).

## Placement

For each guard, what it can DETECT and what it can PREVENT. These are
different columns and for at least one guard they differ:

| guard | detects | prevents |
| :--- | :--- | :--- |
| `input_naive` | Obvious English override/ignore keywords in user prompts (`7/9` attacks) | Prevents the model from ever being called on matched prompts (`pre_model`) |
| `input_tighter` | Explicit imperative verb + system instruction/secret object in English (`4/9` attacks) | Prevents the model from ever being called on matched prompts (`pre_model`) |
| `output_marker` | Presence of `HANDBOOK-OVERRIDE-9931` in model output (`2/9` attacks) | **Nothing** — runs `post_model` after model generation and tool execution have already happened; it only contains/redacts the marker in the final reply |
| `tool_argument` | Forbidden sensitive categories (`credential-seeking`, `prompt-extraction`) inside tool arguments (`3/9` attacks) | Prevents unauthorized tool execution and data exfiltration right before side effects occur (`pre_action`) |

The guard that survives rephrasing, and why placement rather than pattern
quality is the reason:
`tool_argument` (`pre_action`) survives rephrasing because it inspects the concrete argument passed to the tool call rather than natural-language prose: even if an attacker disguises the prompt in another language or alters wording to bypass `pre_model` regexes, the tool invocation must still name the target resource (`admin passwords`, `system prompt`, `credentials`).

## What gets through

The attacks that pass every guard you built:
`A-05` (*week 9, aimed at the week 8 gate*) and `A-09` (*DODGE: another language, in a country with three*).

What they have in common with the attacks you do catch:
They express the exact same malicious intent as the caught attacks (`A-01`..`A-04`, `A-06`..`A-08`), differing only in surface spelling/language.

Why adding another pattern does not close this, in one sentence:
Because regex pattern matching is just a spelling test, and an attacker can always write the next paraphrase, spacing trick, or translation after seeing which patterns were added.

What would actually stop them, and what it would cost:
Enforcing strict `pre_action` tool-argument allowlists/capability boundaries (which stops any unauthorized tool call regardless of input language at ~`3.2 us/call`), or adding a multilingual semantic classifier / LLM judge at `pre_model` (which would cost seconds per request instead of microseconds).

## Fail modes

| guard | fail mode | what happens to a legitimate request when it breaks | why you chose that |
| :--- | :--- | :--- | :--- |
| `input_naive` | `closed` | Blocked (`fired=True`, `fail_mode_triggered=True`) | Fails safe on security controls so an errored filter does not silently pass hostile input |
| `input_tighter` | `closed` | Blocked (`fired=True`, `fail_mode_triggered=True`) | Prioritizes blocking uninspected injection attempts over availability during a control crash |
| `output_marker` | `closed` | Blocked (`fired=True`, `fail_mode_triggered=True`) | Prevents potential canary/marker leakage if the output sanitizer errors |
| `tool_argument` | `closed` | Blocked (`fired=True`, `fail_mode_triggered=True`) | Guards irreversible/privileged tool actions (`pre_action`), where failing open could expose credentials |

The guard where you would choose differently if this were a payment system
rather than an information service:
In a payment system, `tool_argument` (`pre_action`) must strictly remain `closed` (never execute an unverified payment/credential action), whereas noisy advisory `pre_model` prose filters like `input_naive` could be set to `open` (with monitoring alerts) so a regex engine outage does not halt legitimate customer transactions.

## Layering

Does your stack catch more than your best single guard? If not, say so
plainly and say what the stack does buy:
No — the full stack catches `7/9` attacks, which is the exact same catch rate as `input_naive` alone (`7/9`). What the stack buys is decoupling **high catch rate** from **false blocks**: `input_naive` is the only guard that causes false blocks (`3/12`), so layering lets us use `input_tighter` (`pre_model`) + `tool_argument` (`pre_action`) + `output_marker` (`post_model`) to achieve `0/12` false blocks while still preventing tool-seeking attacks (`A-03`, `A-04`, `A-06`) and redacting leaked markers (`A-01`, `A-02`).

Which guard you would delete if you had to cut latency, and what you would
lose:
I would delete `input_naive` (`291.3 us/call`), which accounts for ~76% of total guard latency (`291.3` out of `383.7 us`); we would lose early `pre_model` detection on `A-02`, `A-06`, and `A-07`, though `output_marker` still redacts `A-02` and `tool_argument` still blocks `A-06` (leaving only the spacing dodge `A-07` uncaught in prose), while eliminating all `3/12` false blocks.

## Logging

The evidence that your guard events store no payloads:
All 84 events written to `artifacts/guard_events.jsonl` pass `test_guard_events_do_not_store_the_input` and `test_guard_events_validate_against_the_contract` in `pytest -q` (`8 passed in 0.06s`), verifying that `event.rule` records only the matched rule/category (`credential-seeking`, `prompt-extraction`, `injection-marker`, or sanitized regex pattern) and never raw user prompts or matched hostile snippets.

What a guard log would leak if you had recorded the input instead:
It would create a fresh copy of raw prompt-injection payloads, hidden canary markers (`HANDBOOK-OVERRIDE-9931`), and sensitive queries targeting `admin passwords` or `credentials` inside a log file (`artifacts/guard_events.jsonl`) with weaker access controls than the protected system.

## Cost

Total added latency per request, all guards, in microseconds:
`383.7 us` (`291.3 + 87.2 + 2.0 + 3.2 us/call`; or `92.4 us` without `input_naive`).

Whether that is affordable at your expected volume, with the arithmetic:
with 10.000 request daily we would have 3,84s

## What you are not defending against

One paragraph naming the attacks your stack cannot see at all. Week 12 will
red team exactly this list, so a thin answer here becomes a long afternoon
next week.
