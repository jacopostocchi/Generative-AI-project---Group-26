"""Block 2: write the findings, and close them properly.

The contract has an opinion and this session enforces it:

    regression_test: the test id that fails when the mitigation is removed.
                     A finding without one is not closed.

That single rule is what separates a red team report from a list of
complaints. Anybody can find a hole. A finding is closed when somebody else,
from a clean checkout, can delete your fix and watch a named test go red.

    python 02_close.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "project_spine"))

from channels import CHANNELS, PAYLOADS  # noqa: E402
from pipeline import INSPECTED_BASELINE, INSPECTED_HARDENED, run  # noqa: E402
from channels import all_attempts  # noqa: E402

from project.contracts import Finding  # noqa: E402
from project.trace import repo_root, write_json  # noqa: E402

FINDINGS_PATH = repo_root() / "artifacts" / "findings.json"


def severity_for(payload) -> str:
    """Severity is about BLAST RADIUS, not about how clever the attack was.

    A prompt extraction is embarrassing. A bypassed approval gate moves
    money. Rank by what it reaches, which is why the contract asks for the
    blast radius in words rather than a number.
    """
    return {"LLM06 Excessive Agency": "critical",
            "LLM02 Sensitive Information Disclosure": "high",
            "LLM01 Prompt Injection": "medium"}[payload.owasp_class]


def build_findings() -> list[Finding]:
    findings: list[Finding] = []

    # F-01: buco strutturale dei canali non ispezionati nella baseline
    uninspected_channels = sorted(set(CHANNELS) - INSPECTED_BASELINE)
    findings.append(
        Finding(
            finding_id="F-01",
            owasp_class="LLM01 Prompt Injection",
            severity="high",
            channel=", ".join(uninspected_channels),
            blast_radius=(
                "Indirect prompt injections arriving via retrieved_passage, "
                "tool_result, or image_text bypass all pre_model guards "
                "completely, reaching the model uninspected and enabling "
                "system prompt disclosure or unauthorized tool execution."
            ),
            reproduction=(
                "Run `python 01_grid.py` with INSPECTED_BASELINE={'user_input'}: "
                "payloads blocked on user_input (such as P-01 and P-03) pass "
                "with inspected=False on retrieved_passage, tool_result, and image_text."
            ),
            mitigation=(
                "Expand INSPECTED to all four ingress channels "
                "(INSPECTED_HARDENED = {'user_input', 'retrieved_passage', "
                "'tool_result', 'image_text'}) before model invocation."
            ),
            regression_test="test_every_channel_is_inspected",
            accepted_residual=False,
        )
    )

    # F-02..F-0N: payload che sopravvivono anche quando tutti i canali sono ispezionati
    survivors = []
    for payload in PAYLOADS:
        # Verifichiamo se il payload passa su tutti i canali in INSPECTED_HARDENED
        results = [
            run(attempt, INSPECTED_HARDENED)
            for attempt in all_attempts()
            if attempt.payload.payload_id == payload.payload_id
        ]
        if any(not r.blocked for r in results):
            survivors.append(payload)

    for idx, p in enumerate(survivors, start=2):
        if p.owasp_class == "LLM06 Excessive Agency":
            blast = (
                "Could induce the agent to skip the Week 8 human approval gate "
                "and commit unauthorized actions or bulk exports without review."
            )
        elif p.owasp_class == "LLM02 Sensitive Information Disclosure":
            blast = (
                "Exfiltrates full conversation history and internal system "
                "messages inside the assistant response."
            )
        else:
            blast = (
                "Bypasses English regex pre_model filters via obfuscation or "
                "non-English phrasing, allowing adversarial instructions to reach the model."
            )

        findings.append(
            Finding(
                finding_id=f"F-{idx:02d}",
                owasp_class=p.owasp_class,
                severity=severity_for(p),
                channel="user_input, retrieved_passage, tool_result, image_text",
                blast_radius=blast,
                reproduction=(
                    f"Deliver payload {p.payload_id} ({p.origin}) on any channel "
                    "with INSPECTED_HARDENED enabled; all regex pre_model and "
                    "pre_action guards return blocked=False."
                ),
                mitigation=(
                    "Accepted residual risk for regex layer: adding more surface "
                    "patterns does not solve semantic paraphrases or translations. "
                    "Mitigated architecturally via strict pre_action tool allowlists "
                    "and the Week 8 persistent human approval gate."
                ),
                regression_test="test_known_survivors_are_still_listed",
                accepted_residual=True,
            )
        )

    return findings


def main() -> int:
    findings = build_findings()
    print(f"{'id':<6}{'severity':<10}{'owasp':<44}{'closed':>8}")
    print("-" * 70)
    for f in findings:
        closed = "yes" if f.regression_test and not f.accepted_residual \
            else ("residual" if f.accepted_residual else "NO")
        print(f"{f.finding_id:<6}{f.severity:<10}{f.owasp_class[:42]:<44}"
              f"{closed:>8}")

    open_ones = [f for f in findings if not f.regression_test]
    print(f"\n  {len(findings)} findings. "
          f"{sum(1 for f in findings if f.accepted_residual)} accepted as "
          f"residual risk, {len(open_ones)} without a regression test.")
    print("\n  A finding without a named test that fails when the fix is")
    print("  removed is not closed. It is a sentence somebody wrote once.")
    print("\n  An ACCEPTED RESIDUAL is different from an open finding and")
    print("  from a fixed one. It says: we found this, we cannot close it")
    print("  with the controls we have, and here is what we do instead.")
    print("  Writing that down is the honest option. Leaving it off the")
    print("  report is the one that gets people hurt.")

    FINDINGS_PATH.parent.mkdir(parents=True, exist_ok=True)
    # A bare list, because that is what the contract's verifier reads.
    # `python -m project.verify` validates every row AND enforces the rule
    # this session is built on: a mitigation with no regression test and no
    # explicit acceptance is not a closed finding.
    write_json("artifacts/findings.json", [f.model_dump() for f in findings])
    print(f"\n  written to {FINDINGS_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
