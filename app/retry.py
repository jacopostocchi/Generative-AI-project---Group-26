"""The retry ladder. TODO 1 and 2.

Four responses to a failing step, and the lecture's instruction is to choose
one per step IN ADVANCE, by consequence, and to record which one fired:

    retry     the same call again, because the failure looks transient
    fallback  a different, worse call that is more likely to work
    degrade   answer partially, and say what is missing
    escalate  stop and ask a human

The policy is data, not control flow. That is what lets the same pipeline
run with one attempt in a fast test and three in the lab, and it is what
makes the policy reviewable. A try and except at every call site is the
thing this replaces, and finding fourteen of them later is the reason.
"""

from __future__ import annotations

import random
import time
from dataclasses import dataclass, field

from .faults import ContractDrift, RateLimited, ServerError, ToolTimeout


@dataclass
class StepPolicy:
    attempts: int = 3
    base_delay: float = 0.05
    jitter: bool = True
    max_elapsed: float = 5.0
    on_exhausted: str = "degrade"       # or "escalate"


@dataclass
class Attempt:
    n: int
    error: str | None
    slept: float = 0.0


@dataclass
class StepResult:
    value: object = None
    ok: bool = False
    attempts: list[Attempt] = field(default_factory=list)
    used_fallback: bool = False
    outcome: str = "ok"                 # ok | fallback | degraded | escalated

    @property
    def tries(self) -> int:
        return len(self.attempts)


# --------------------------------------------------------------------------
# TODO 1. Which errors deserve a second call?
# --------------------------------------------------------------------------

def is_retryable(exc: BaseException) -> bool:
    """True se l'errore è transitorio e merita un retry; False per drift o errori permanenti."""
    return isinstance(exc, (RateLimited, ServerError, ToolTimeout))


# --------------------------------------------------------------------------
# TODO 2. Backoff with jitter, capped twice.
# --------------------------------------------------------------------------

def call_with_policy(fn, *args, policy: StepPolicy, fallback=None,
                     validate=None, **kwargs) -> StepResult:
    attempts: list[Attempt] = []
    start_time = time.monotonic()

    # 1. Tentativi con la funzione primaria
    for n in range(1, policy.attempts + 1):
        try:
            val = fn(*args, **kwargs)
            if validate is not None:
                validate(val)
            attempts.append(Attempt(n=n, error=None, slept=0.0))
            return StepResult(value=val, ok=True, attempts=attempts, used_fallback=False, outcome="ok")
        except BaseException as exc:
            err_name = type(exc).__name__
            elapsed = time.monotonic() - start_time

            # Calcolo del ritardo (backoff esponenziale + eventuale jitter)
            delay = policy.base_delay * (2 ** (n - 1))
            if policy.jitter:
                delay *= random.uniform(0.5, 1.5)

            # Verifica se possiamo riprovare:
            # Errore deve essere transitorio, dobbiamo avere ancora tentativi e non superare max_elapsed
            can_retry = is_retryable(exc) and (n < policy.attempts) and ((elapsed + delay) < policy.max_elapsed)

            if can_retry:
                time.sleep(delay)
                attempts.append(Attempt(n=n, error=err_name, slept=delay))
            else:
                attempts.append(Attempt(n=n, error=err_name, slept=0.0))
                break

    # 2. Se la funzione primaria fallisce, prova il fallback
    if fallback is not None:
        try:
            val = fallback(*args, **kwargs)
            if validate is not None:
                validate(val)
            return StepResult(
                value=val,
                ok=True,
                attempts=attempts,
                used_fallback=True,
                outcome="fallback",
            )
        except BaseException:
            pass

    # 3. Se fallisce anche il fallback (o non esiste), degrada o scala
    return StepResult(
        value=None,
        ok=False,
        attempts=attempts,
        used_fallback=False,
        outcome=policy.on_exhausted,
    )
