# Week 8: retries, recovery, and a human approval gate

Copy this into your `DECISIONS.md` and fill it in.

---

## Week 8

**Run conditions.** fault seed: [42 ] | attempts: [3 ] | base delay: [ 0.02/0.05 S] |
max elapsed: [3s ] | LangGraph [version] | date: [2026-11-03]

### 1. Which errors are retryable

Retryable: [ ToolTimeout, RateLimited, ServerError ]

Deliberately NOT retryable: [ContractDrift ], because [the call was succesfull, it's a json problem, timing will not solve the issue ].

[The one that matters is contract drift. Say in one sentence why retrying a
call that succeeded is worse than useless.]
Retrying a call that was successful (200 OK) returns exactly the same response, with the field renamed on each attempt, unnecessarily consuming time and the retry budget without ever resolving the schema issue.

### 2. The fault matrix

        | | correct | WRONG | degraded | failed |
| baseline | 1        | 0        | 2      | 5 |
| hardened | 0        | 0        | 7      | 1 |

What hardening actually bought:

[If your answer is "more correct answers", look at the table again. Count
the failed column before and after.]

Hardening did not increase the number of ‘correct’ responses (which fell from 1 to 0 because partial data is classified as degraded rather than complete), but it reduced unhandled crashes from 5 to just 1 case (`empty`), whilst keeping the number of `WRONG` responses at 0 and forcing the pipeline to explicitly state what is missing rather than making things up.

### 3. The empty result

An empty result is not an error. My pipeline treats it as [degraded / missing data ], because [ it dosn't want to waste resources].

### 4. The gate

Gated step: [ submit]. The others are not gated because [These are read-only and data-transforming operations with no external side-effects ].

An unanswered approval after the timeout: [ ]. That protects [the internl system from unwanted injections without the need of an human ].

The approval payload carries [raw parameters ] and deliberately does not carry [ LLM summary].

### 5. The duplicate the state does not show

I put a side effect above the interrupt. It executed [2 ] times. The recorded
state showed it [ 1] times.

What that means for anything my gated node does before it asks:

[Any side-effects or external writes inserted before the `interrupt()` function are re-executed from the start when the process resumes (`resume`), resulting in the operation being executed twice in the real world whilst only a single record is saved in the state. No write operations must be placed above the call to `interrupt()`.]

### Deferred

[Anything you did not get to, and why.]
