"""Checks that need no human to look at the image, and the outcome table.

When the input was text you could always go and read the source. When the
input is an image, checking an extraction means looking at the image, and
nobody looks at ten thousand images. These functions are the only eyes the
system has.

Every check here is a function. None of them calls a model. That is the week
4 lesson in a new costume: the cheapest critic is a function, and a judge
that shares the extractor's blind spot is not a control.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

GROUPS = {
    "identity": ["invoice_number", "purchase_order", "currency"],
    "amounts": ["net_amount", "vat_amount", "total_amount"],
}
ALL_FIELDS = [f for g in GROUPS.values() for f in g]

VAT_RATE = 0.17
INVOICE_RE = re.compile(r"^INV-\d{3}-LU$")
PO_RE = re.compile(r"^PO-\d{4}-\d{4}$")
CURRENCIES = {"EUR"}


def parse_amount(text: str | None) -> float | None:
    """Luxembourg prints one thousand as `1 129.23`. `float()` refuses it.

    Note what this does NOT do: it does not strip every space and hope. A
    space is removed only where it separates a digit from a group of exactly
    three, which is what a thousands separator is. Strip blindly instead and
    "12 34 56" becomes 123456, which is three numbers welded into one, and
    no later check will ever tell you that happened.
    """
    if text is None:
        return None
    s = str(text).replace("\u00a0", " ").replace("EUR", "").strip()
    # A thousands separator groups digits in THREES. Requiring that is what
    # separates "1 129.23", which is one number, from "12 34 56", which is
    # three numbers that a blind strip would silently weld into 123456.
    s = re.sub(r"(?<=\d) (?=\d{3}\b)", "", s)
    if "," in s and "." in s:
        s = s.replace(",", "")           # 1,129.23
    elif re.fullmatch(r"-?\d+,\d{1,2}", s):
        s = s.replace(",", ".")          # 1129,23
    if not re.fullmatch(r"-?\d+(\.\d{1,2})?", s):
        return None
    return round(float(s), 2)


@dataclass
class CheckReport:
    fired: list[str]
    parsed: dict[str, float | None]

    @property
    def clean(self) -> bool:
        return not self.fired


# --------------------------------------------------------------------------
# TODO 3, answered. Four checks, all deterministic, none of them a model.
# --------------------------------------------------------------------------

def run_checks(fields: dict[str, str | None]) -> CheckReport:
    """Every check that runs without a human looking at the image."""
    fired = []
    
    # 0. Prepariamo i numeri convertendo le stringhe in float
    net = parse_amount(fields.get("net_amount"))
    vat = parse_amount(fields.get("vat_amount"))
    total = parse_amount(fields.get("total_amount"))
    
    parsed = {
        "net": net,
        "vat": vat,
        "total": total
    }

    # 1. Controllo Aritmetico: net + vat == total (arrotondato al centesimo)
    if net is not None and vat is not None and total is not None:
        # Usiamo round o tolleranza per evitare errori di precisione binaria in Python (es. 1.53999)
        if abs((net + vat) - total) >= 0.01:
            fired.append(f"Arithmetic error: net ({net}) + vat ({vat}) != total ({total})")
    else:
        fired.append("Arithmetic error: missing amounts to calculate")

    # 2. Controllo Aliquota IVA: vat / net == VAT_RATE (17%)
    if net is not None and vat is not None and net != 0:
        expected_vat = round(net * VAT_RATE, 2)
        if abs(vat - expected_vat) >= 0.01:
            fired.append(f"VAT rate error: {vat} is not 17% of {net}")

    # 3. Controllo Formato (Regex e Valuta)
    inv_num = fields.get("invoice_number")
    if not inv_num or not INVOICE_RE.match(inv_num):
        fired.append(f"Format error: Invalid invoice number '{inv_num}'")

    currency = fields.get("currency")
    if currency not in CURRENCIES:
        fired.append(f"Format error: Unknown currency '{currency}'")

    po_num = fields.get("purchase_order")
    # Il Purchase Order è opzionale: scatta l'errore SOLO se c'è ma il formato è sbagliato
    if po_num is not None and str(po_num).strip() != "":
        if not PO_RE.match(po_num):
            fired.append(f"Format error: Invalid purchase order '{po_num}'")

    # 4. Controllo Plausibilità (range ragionevole per il totale)
    if total is not None:
        if total <= 0 or total > 50000:
            fired.append(f"Plausibility error: Total amount {total} is out of expected range")

    return CheckReport(fired=fired, parsed=parsed)


# --------------------------------------------------------------------------
# The outcome table. This is the measurement the session exists to produce.
# --------------------------------------------------------------------------

OUTCOMES = ("correct", "WRONG", "caught", "refused", "false_alarm")


def classify(truth: dict, report: CheckReport) -> str:
    """Five outcomes. Only one of them is a silent bad extraction.

    correct      every amount right, checks silent. What you wanted.
    false_alarm  every amount right, checks fired. A check that cries wolf
                 costs a human's attention, so it is a defect too, and a
                 cheap one to measure.
    caught       an amount wrong, checks fired. The system working.
    WRONG        an amount wrong, checks silent. THIS is the column that
                 matters, and it is the only row a human would have had to
                 open the image to find.
    refused      no usable amount came back, which is at least honest.

    Judged on all three amounts rather than on the total alone. A run that
    reads the total correctly out of the wrong column, and the net out of
    the wrong column too, is not a correct extraction, and scoring only the
    total would call it one.
    """
    got = report.parsed
    pairs = (("net", "net_amount"), ("vat", "vat_amount"),
             ("total", "total_amount"))

    # A value that came back and disagrees with the truth is an error, and it
    # is judged FIRST. Checking "did the total come back" first instead looks
    # reasonable and is wrong: a run that refuses the total while quietly
    # misreading the net would be filed as an honest refusal. That happens
    # for real on this corpus, on INV-003 under compression, where the net
    # comes back as 955.15 rather than 965.15 and the total comes back null.
    wrong = [f for k, f in pairs
             if got[k] is not None and abs(got[k] - truth[f]) >= 0.01]
    if wrong:
        return "WRONG" if report.clean else "caught"

    if any(got[k] is None for k, _ in pairs):
        return "refused"

    return "correct" if report.clean else "false_alarm"


def tally(rows: list[dict]) -> dict[str, int]:
    return {o: sum(1 for r in rows if r.get("outcome") == o) for o in OUTCOMES}



AUTO_APPROVE_LIMIT_EUR = 1000.0

def code_triage(fields: dict, report) -> tuple[bool, str]:
    """Decide whether this invoice may skip the human gate."""
    # Nessuna stringa in `fields` viene mai letta qui: usiamo solo `report` (booleani e numeri).
    
    # 1. Rifiuta se almeno un controllo deterministico ha segnalato anomalie
    if not report.clean:
        return False, f"checks fired: {report.fired[0]}"

    # 2. Recupera il totale già convertito in float
    total = report.parsed.get("total")
    if total is None:
        return False, "no readable total"

    # 3. Rifiuta se l'importo supera il limite consentito per l'auto-approvazione (1000.0 EUR)
    if total > AUTO_APPROVE_LIMIT_EUR:
        return False, f"total {total:.2f} > {AUTO_APPROVE_LIMIT_EUR:.2f}"

    # Se tutti i controlli sono passati e l'importo è entro il limite, approva
    return True, f"clean and total {total:.2f} <= {AUTO_APPROVE_LIMIT_EUR:.2f}"