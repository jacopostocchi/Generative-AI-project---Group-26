"""The pipeline as a graph, with one gated step. TODO 3 to 5.

Four nodes. Three of them execute automatically and one stops and asks a
human, and which one is a decision about consequence rather than about
confidence.
"""

from __future__ import annotations

from typing import Annotated, TypedDict

from .faults import ContractDrift, FaultPlan
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from .retry import StepPolicy, call_with_policy

from . import tools


def append(a: list, b: list) -> list:
    return a + b


class CaseState(TypedDict):
    case_id: str
    topic: str
    passages: list[str]
    fee: dict
    draft: str
    submitted: bool
    decision: str
    degraded: bool
    missing: Annotated[list[str], append]
    events: Annotated[list[str], append]
    side_effects: Annotated[list[str], append]


SEARCH_POLICY = StepPolicy(attempts=3, base_delay=0.05, jitter=True,
                           max_elapsed=3.0, on_exhausted="degrade")
FEES_POLICY = StepPolicy(attempts=3, base_delay=0.05, jitter=True,
                         max_elapsed=3.0, on_exhausted="degrade")


def validate_fee(value) -> None:
    """TODO 4. Where contract drift is caught."""
    if not isinstance(value, dict) or "fee_eur" not in value:
        raise ContractDrift(f"Contract drift detected: missing 'fee_eur' in response {value}")
    
    if not isinstance(value["fee_eur"], (int, float)):
        raise ContractDrift(f"Contract drift detected: 'fee_eur' is not numeric: {value['fee_eur']}")


# --------------------------------------------------------------------------
# TODO 3. The nodes, each with its own policy.
# --------------------------------------------------------------------------

def gather(state: CaseState, plan: FaultPlan) -> dict:
    """TODO 3a. Search, with retries and a fallback."""
    topic = state["topic"]
    
    result = call_with_policy(
        tools.search,
        plan,
        topic,
        policy=SEARCH_POLICY,
        fallback=tools.keyword_fallback,
    )

    missing = []
    events = []
    passages = []

    if not result.ok or result.value is None:
        missing.append("search")
        events.append(f"gather:{result.outcome}")
    elif len(result.value) == 0:
        missing.append("handbook passages")
        events.append("gather:empty")
    else:
        passages = result.value
        if result.used_fallback:
            events.append("gather:fallback")
        else:
            events.append("gather:ok")

    return {
        "passages": passages,
        "missing": missing,
        "events": events,
    }


def price(state: CaseState, plan: FaultPlan) -> dict:
    """TODO 3b. The fee lookup, passing `validate_fee` to the policy."""
    topic = state["topic"]

    result = call_with_policy(
        tools.fees,
        plan,
        topic,
        policy=FEES_POLICY,
        validate=validate_fee,
    )

    missing = []
    events = []
    fee = {}

    if result.ok and result.value is not None:
        fee = result.value
        events.append("price:ok")
    else:
        missing.append("fees")
        events.append(f"price:{result.outcome}")

    return {
        "fee": fee,
        "missing": missing,
        "events": events,
    }


def draft(state: CaseState) -> dict:
    """TODO 5. The goal predicate, and what a partial answer says."""
    passages = state.get("passages", [])
    fee_data = state.get("fee", {})
    missing = state.get("missing", [])

    lines = []

    # 1. Informazioni informative
    if passages:
        text_snippets = [
            p.get("snippet", str(p)) if isinstance(p, dict) else getattr(p, "snippet", str(p))
            for p in passages
        ]
        lines.append(" ".join(text_snippets))
    elif "search" in missing or "handbook passages" in missing:
        lines.append("Handbook information is currently unavailable.")

    # 2. Informazioni tariffarie
    if fee_data and isinstance(fee_data, dict) and "fee_eur" in fee_data:
        lines.append(f"The fee is €{fee_data['fee_eur']:.2f}.")
    elif "fees" in missing:
        lines.append("Fee details could not be retrieved at this time.")

    # 3. Dichiarazione esplicita per i dati mancanti
    if missing:
        missing_str = ", ".join(sorted(set(missing)))
        lines.append(f"[Partial answer: missing data for {missing_str}]")

    text = "\n\n".join(lines).strip()
    if not text:
        text = "Service temporarily unavailable. Unable to retrieve handbook or fee details."

    return {
        "draft": text,
        "degraded": bool(missing),
    }


def submit(state: CaseState) -> dict:
    """The gated step. Exactly one, chosen by consequence.

    Everything above the interrupt runs AGAIN on resume, because the node
    re-executes from its first line. Put nothing here that writes.

    And the part the state will not show you: the first execution never
    returns, so its return value is discarded while whatever it did to the
    outside world is not. A write above this line happens twice and appears
    once. `02_gate.py` demonstrates it.
    """
    decision = interrupt({
        "action": "submit_case",
        "case_id": state["case_id"],
        # The exact arguments, not a summary the model wrote. The model
        # whose judgment you are checking would also be writing the account
        # of it.
        "arguments": {"topic": state["topic"], "fee": state.get("fee", {})},
        "evidence": state.get("passages", []),
        "degraded": state.get("degraded", False),
        "missing": sorted(set(state.get("missing", []))),
    })

    verdict = decision.get("verdict")
    if verdict == "approve":
        return {"submitted": True, "decision": "approve",
                "side_effects": [f"SUBMITTED {state['case_id']}"],
                "events": [f"gate:approve:{decision.get('by', '?')}"]}
    if verdict == "edit":
        edited = decision.get("arguments", {})
        return {"submitted": True, "decision": "edit",
                "fee": edited.get("fee", state.get("fee", {})),
                "side_effects": [f"SUBMITTED {state['case_id']} (edited)"],
                "events": [f"gate:edit:{decision.get('by', '?')}"]}
    return {"submitted": False, "decision": verdict or "reject",
            "events": [f"gate:{verdict or 'reject'}:"
                       f"{decision.get('by', '?')}"]}


def build(plan: FaultPlan, saver):
    graph = StateGraph(CaseState)
    graph.add_node("gather", lambda s: gather(s, plan))
    graph.add_node("price", lambda s: price(s, plan))
    graph.add_node("draft", draft)
    graph.add_node("submit", submit)
    graph.add_edge(START, "gather")
    graph.add_edge("gather", "price")
    graph.add_edge("price", "draft")
    graph.add_edge("draft", "submit")
    graph.add_edge("submit", END)
    return graph.compile(checkpointer=saver)


def initial(case_id: str, topic: str) -> CaseState:
    return {"case_id": case_id, "topic": topic, "passages": [], "fee": {},
            "draft": "", "submitted": False, "decision": "",
            "degraded": False, "missing": [], "events": [],
            "side_effects": []}



from pathlib import Path

_GATE_DB = Path(__file__).resolve().parents[1] / "artifacts" / "gate_checkpoints.sqlite"


def _build_approval_graph(saver: SqliteSaver):
    g = StateGraph(CaseState)
    g.add_node("submit", submit)
    g.add_edge(START, "submit")
    g.add_edge("submit", END)
    return g.compile(checkpointer=saver)


def request_approval(payload: dict, unattended: bool) -> dict:
    """Gate the irreversible submission step around the `submit` node."""
    if unattended:
        return {"verdict": "timeout", "by": "unattended"}

    _GATE_DB.parent.mkdir(parents=True, exist_ok=True)
    case_id = payload.get("case_id", "default")
    args = payload.get("arguments", {})
    state = initial(case_id=case_id, topic=args.get("topic", ""))
    state["fee"] = args.get("fee", {})
    state["passages"] = payload.get("evidence", [])
    state["degraded"] = payload.get("degraded", False)
    state["missing"] = list(payload.get("missing", []))

    config = {"configurable": {"thread_id": f"gate-{case_id}"}}
    with SqliteSaver.from_conn_string(str(_GATE_DB)) as saver:
        approval_graph = _build_approval_graph(saver)
        result = approval_graph.invoke(state, config=config)

        if "__interrupt__" in result:
            prompt_data = result["__interrupt__"][0].value
            print(
                f"\n[APPROVAL REQUIRED] action={prompt_data.get('action')} "
                f"case_id={prompt_data.get('case_id')}"
            )
            print(f"Arguments: {prompt_data.get('arguments')}")
            choice = input("Verdict [approve / reject / timeout]: ").strip().lower()
            if choice not in {"approve", "edit", "reject", "timeout"}:
                choice = "timeout"
            resume_val = {"verdict": choice, "by": "human"}
            approval_graph.invoke(Command(resume=resume_val), config=config)
            return resume_val

    return {"verdict": result.get("decision") or "timeout", "by": "system"}