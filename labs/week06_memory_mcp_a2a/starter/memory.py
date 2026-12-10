"""The memory store, and the handle. TODO 1 to 3.

Two things live here and they are easy to confuse.

**Memory** is what the agent remembers about a resident across runs: facts,
written once and searched later. It is a store.

**A handle** is a name for a piece of state that the agent carries in its own
messages. It is not memory, it is an address. `open_case` mints one, and
every later call passes it back as an ordinary argument.

The distinction is the whole week. Block 2 shows why: when the protocol stops
carrying state for you, the state does not vanish, it becomes an argument
with a name the model can see.
"""

from __future__ import annotations

import json
import secrets
import time
from dataclasses import dataclass, field
from pathlib import Path

import uuid
from datetime import datetime, timedelta, timezone

DEFAULT_PATH = Path("artifacts/memory_store.json")


@dataclass
class Fact:
    subject: str
    kind: str
    text: str
    handle: str
    written_at: str


@dataclass
class MemoryStore:
    """A file-backed store. Deliberately not a database and not a vector store.

    Week 7 replaces `search` with real retrieval over embeddings. Keep the
    keyword version behind this one method and next week costs you ten lines
    instead of a refactor.
    """

    path: Path = DEFAULT_PATH
    facts: list[Fact] = field(default_factory=list)
    cases: dict[str, str] = field(default_factory=dict)

# ----------------------------------------------------------------
    # TODO 1: Writing, and the handle it returns.
    # ----------------------------------------------------------------

    def write(self, subject: str, kind: str, text: str) -> str:
        """Append one fact and return a handle for it."""
        
        # Generiamo un handle sicuro e casuale
        handle = f"fact-{uuid.uuid4().hex[:12]}"
        
        # Creiamo il timestamp per il campo written_at
        now_str = datetime.now(timezone.utc).isoformat()
        
        # Creiamo l'oggetto Fact usando ESATTAMENTE i campi definiti in cima al file
        new_fact = Fact(
            subject=subject,
            kind=kind,
            text=text,
            handle=handle,
            written_at=now_str
        )
        
        # Aggiungiamo alla lista e salviamo su disco
        self.facts.append(new_fact)
        self.save() 
        
        return handle

    # ----------------------------------------------------------------
    # TODO 2. Searching, and what k costs.
    # ----------------------------------------------------------------

    def search(self, subject: str, query: str, k: int = 3) -> list[str]:
        """Return at most k remembered facts about ONE subject."""
        
        # Filtriamo sulla lista corretta 'self.facts' accedendo all'attributo .subject
        subject_records = [
            record for record in self.facts 
            if record.subject == subject
        ]
        
        query_words = set(query.lower().split())
        scored_records = []
        
        for record in subject_records:
            # Accediamo all'attributo .text dell'oggetto Fact
            text = record.text
            record_words = set(text.lower().split())
            
            score = len(query_words.intersection(record_words))
            
            if score > 0:
                scored_records.append((score, text))
                
        scored_records.sort(key=lambda x: x[0], reverse=True)
        results = [item[1] for item in scored_records[:k]]
        
        return results

# ----------------------------------------------------------------
    # TODO 3. Forgetting, which is not optional.
    # ----------------------------------------------------------------

    def forget(self, handle: str) -> bool:
        """Hard delete by handle. Return whether it existed."""
        original_length = len(self.facts)
        
        # Sovrascriviamo la lista mantenendo solo i fatti che NON hanno quell'handle
        self.facts = [f for f in self.facts if f.handle != handle]
        
        # Se la lunghezza è cambiata, significa che abbiamo rimosso l'elemento
        if len(self.facts) < original_length:
            self.save() # Aggiorna il file JSON su disco
            return True
            
        return False

    # ----------------------------------------------------------------
    # The handle, which is block 2's subject
    # ----------------------------------------------------------------

    def open_case(self, subject: str) -> str:
        """Mint an explicit handle for a piece of ongoing state."""
        handle = f"case-{secrets.token_hex(6)}"
        self.cases[handle] = subject
        self.save()
        return handle

    def subject_of(self, handle: str) -> str | None:
        return self.cases.get(handle)

    # ----------------------------------------------------------------
    # Persistence
    # ----------------------------------------------------------------

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps({
            "facts": [vars(f) for f in self.facts],
            "cases": self.cases,
        }, indent=2, ensure_ascii=False), encoding="utf-8")

    @classmethod
    def load(cls, path: Path = DEFAULT_PATH) -> "MemoryStore":
        store = cls(path=path)
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            store.facts = [Fact(**f) for f in data.get("facts", [])]
            store.cases = data.get("cases", {})
        return store
