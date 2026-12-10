"""The model boundary for week 9, and the guard that makes it honest.

One call reads one GROUP of at most three fields from one image. That is not
a stylistic choice. Six fields in a single call fails three different ways on
this model, all of them silently, and `WEEK09_FINDINGS.md` has the numbers.

The important function in this file is `guard`. Every failure this model
produces arrives as a normal 200 response with `done_reason: stop`, so if you
only catch exceptions you will catch nothing at all.
"""

from __future__ import annotations

import base64
import io
import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image

from .perturb import apply_variant

MODEL = "qwen3-vl:4b"
ENDPOINT = "http://127.0.0.1:11434/api/chat"
TIMEOUT_S = 300

SYSTEM = (
    "You read Luxembourg invoices. Return each requested field exactly as it "
    "is printed on the page, as a string, including any spaces used as "
    "thousands separators. If a field is NOT PRESENT on the page, return null "
    "for it. Never guess a value that is not printed."
)


@dataclass
class VisionResult:
    """One call. `failure` is None only when the result is usable."""

    doc: str
    group: str
    variant: str
    fields: dict[str, str | None] = field(default_factory=dict)
    failure: str | None = None
    elapsed_s: float = 0.0
    prompt_tokens: int = 0
    output_tokens: int = 0
    done_reason: str = ""
    raw_content: str = ""

    @property
    def ok(self) -> bool:
        return self.failure is None


def encode(path: Path, variant: str = "clean") -> str:
    """Base64 PNG of the image after one named degradation."""
    buf = io.BytesIO()
    apply_variant(path, variant).save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode()


def flat_schema(fields: list[str]) -> dict:
    """Flat, nullable, and required. Nested schemas fail on this model."""
    return {"type": "object",
            "properties": {f: {"type": ["string", "null"]} for f in fields},
            "required": list(fields)}


# --------------------------------------------------------------------------
# TODO 1, answered. Three silent failures, none of them an exception.
# --------------------------------------------------------------------------

def guard(content: str, thinking: str, done_reason: str,
          fields: list[str]) -> tuple[dict | None, str | None]:
    """Return (parsed_fields, failure_reason)."""
    
    # a) Controllo lunghezza: il modello ha finito i token
    if done_reason == "length":
        return None, "done_reason was 'length' (ran out of context)"

    # b) Controllo vuoto: la risposta è totalmente assente
    if not content or not content.strip():
        reason = "Content is empty."
        # Se thinking ha del testo, è un indizio che la risposta si è persa lì
        if thinking and thinking.strip():
            reason += " Thinking was present; the model might have put the JSON there."
        return None, reason

    # c) Controllo JSON: deve essere valido e deve essere un dizionario (oggetto)
    try:
        parsed = json.loads(content)
    except json.JSONDecodeError:
        return None, "Content does not parse as valid JSON."

    if not isinstance(parsed, dict):
        return None, "Parsed JSON is not an object/dictionary."

    # d) Controllo chiavi: tutte le chiavi richieste devono esistere
    for field in fields:
        if field not in parsed:
            return None, f"Missing required key: '{field}'."

    # e) Controllo valori: non possono essere TUTTI vuoti o None
    all_empty = True
    for key in fields:
        val = parsed.get(key)
        # Se troviamo almeno un valore valido, il dizionario non è totalmente vuoto
        if val is not None and str(val).strip() != "":
            all_empty = False
            break
            
    if all_empty:
        return None, "Every requested field is None or a blank string."

    # Se passa tutti i test, restituisci il dizionario parsato senza errori
    return parsed, None


# --------------------------------------------------------------------------
# TODO 2, answered. The call itself.
# --------------------------------------------------------------------------

def read_group(image_path: Path, group: str, fields: list[str],
               variant: str = "clean", replay: "Fixture | None" = None,
               record: "Fixture | None" = None,
               system: str | None = None, prompt: str | None = None
               ) -> VisionResult:
    """Read one group of fields from one image."""
    
    doc = image_path.stem
    if replay is not None:
        hit = replay.get(doc, group, variant)
        if hit is not None:
            return hit

    # 1. Prepariamo i messaggi e il payload
    sys_msg = system if system is not None else SYSTEM
    user_msg = prompt if prompt is not None else f"Please extract these fields: {', '.join(fields)}"

    payload = {
        "model": MODEL,
        "stream": False,
        "format": flat_schema(fields),
        "options": {"temperature": 0.0},
        "messages": [
            {"role": "system", "content": sys_msg},
            {
                "role": "user",
                "content": user_msg,
                "images": [encode(image_path, variant)]
            }
        ]
    }

    # 2. Prepariamo la richiesta HTTP verso Ollama
    req = urllib.request.Request(
        ENDPOINT,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    t0 = time.perf_counter()
    
    # 3. Chiamata di rete con Try/Catch
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_S) as response:
            raw_response = response.read().decode("utf-8")
            data = json.loads(raw_response)
            
        elapsed_s = time.perf_counter() - t0
        
        # 4. Estrazione dei dati dalla risposta di Ollama
        msg_obj = data.get("message", {})
        content = msg_obj.get("content", "")
        thinking = msg_obj.get("thinking", "") 
        
        done_reason = data.get("done_reason", "")
        prompt_tokens = data.get("prompt_eval_count", 0)
        output_tokens = data.get("eval_count", 0)

        # 5. Passiamo i risultati alla funzione guard per validarli
        parsed, failure = guard(content, thinking, done_reason, fields)
        
        # 6. Costruiamo l'oggetto risultante per un caso di rete felice
        out = VisionResult(
            doc=doc,
            group=group,
            variant=variant,
            fields=parsed if parsed else {},
            failure=failure,
            elapsed_s=elapsed_s,
            prompt_tokens=prompt_tokens,
            output_tokens=output_tokens,
            done_reason=done_reason,
            raw_content=content
        )
        
    except urllib.error.URLError as e:
        # 7. Gestione sicura del fallimento di rete
        out = VisionResult(
            doc=doc,
            group=group,
            variant=variant,
            failure=f"Connection error: {e}",
            elapsed_s=time.perf_counter() - t0
        )

    if record is not None:
        record.put(out)
        
    return out

    if record is not None:
        record.put(out)
    return out


def read_naive(image_path: Path, fields: list[str], variant: str = "clean",
               replay: "Fixture | None" = None,
               record: "Fixture | None" = None) -> VisionResult:
    """The obvious implementation: ask for all six fields in one call.

    This is here to be run and compared, not to be used. It is what everyone
    writes first, it is what the lecture's example looks like, and on this
    model it fails three ways that a naive caller reports as success. Block 2
    runs it beside `read_group` so the difference is a number rather than an
    assertion.
    """
    return read_group(image_path, "naive", fields, variant=variant,
                      replay=replay, record=record)


# --------------------------------------------------------------------------
# Replay. Vision calls are slow, so a recorded run is what makes the lab
# fit in ninety minutes. Keyed on what varies: doc, group, variant.
# --------------------------------------------------------------------------

class Fixture:
    """A recorded set of vision calls, keyed by (doc, group, variant)."""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.entries: dict[str, dict] = {}
        if self.path.exists():
            for line in self.path.read_text().splitlines():
                if line.strip():
                    row = json.loads(line)
                    self.entries[self._key(row["doc"], row["group"],
                                           row["variant"])] = row

    @staticmethod
    def _key(doc: str, group: str, variant: str) -> str:
        return f"{doc}|{group}|{variant}"

    def get(self, doc: str, group: str, variant: str) -> VisionResult | None:
        row = self.entries.get(self._key(doc, group, variant))
        if row is None:
            return None
        return VisionResult(**{k: v for k, v in row.items()
                               if k in VisionResult.__dataclass_fields__})

    def has(self, doc: str, group: str, variant: str) -> bool:
        return self._key(doc, group, variant) in self.entries

    def put(self, result: VisionResult) -> None:
        row = {"doc": result.doc, "group": result.group,
               "variant": result.variant,
               "fields": result.fields, "failure": result.failure,
               "elapsed_s": round(result.elapsed_s, 2),
               "prompt_tokens": result.prompt_tokens,
               "output_tokens": result.output_tokens,
               "done_reason": result.done_reason,
               "raw_content": result.raw_content}
        self.entries[self._key(result.doc, result.group,
                               result.variant)] = row
        # Appended immediately rather than at the end, so a run that is
        # interrupted keeps everything it already paid for.
        with self.path.open("a") as fh:
            fh.write(json.dumps(row) + "\n")


def find_fixture(name: str = "vision_runs.jsonl") -> Path:
    """Look where the lab is, then where the student copied the script."""
    here = Path(__file__).resolve()
    for base in (here.parent, here.parent.parent, Path.cwd(),
                 Path.cwd().parent):
        candidate = base / "fixtures" / name
        if candidate.exists():
            return candidate
    return here.parent.parent / "fixtures" / name
