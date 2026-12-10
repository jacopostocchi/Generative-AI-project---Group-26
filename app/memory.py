"""Stage: memory, behind one `search` method. Replaced in weeks 6 and 7.

Week 6 replaces this file. Copy your `labs/week06/starter/memory.py` over
it; it has no sibling imports, so it needs no edit.

Week 7 replaces the BODY of `MemoryStore.search` and nothing else. The
signature stays exactly as it is below, which is why week 6 told you to keep
the matching inside that one method. Copy your `chunking.py`,
`corpus_loader.py`, and `retrieval.py` into `app/`, make their sibling
imports relative (`from chunking import` becomes `from .chunking import`),
copy the corpus to the root of your repository with
`cp -r labs/week07/corpus corpus`, and call your retriever from `search`.
If you never wired week 6, `search` still has its `@stub` line above it:
delete that line too, or the memory stage keeps reporting itself as a stub.

Keep these names and signatures, because `pipeline.py` calls them:

    MemoryStore.load(path) -> MemoryStore
    MemoryStore.search(subject, query, k=3) -> list[str]

The stub remembers nothing: `search` returns an empty list, which the
pipeline treats as "no memory and no retrieval", and `write` and `forget`
refuse. The handle methods below are week 6's, given complete.
"""

from __future__ import annotations

import json
import secrets
from dataclasses import dataclass, field
from pathlib import Path

from .stub import stub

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
        from .chunking import load_chunks
        from .retrieval import DenseIndex  # oppure l'indice scelto nel tuo DECISIONS.md della week 7
        if not hasattr(MemoryStore, "_index"):
            MemoryStore._index = DenseIndex(load_chunks(600, 80), name="app")
        return [c.text for c in MemoryStore._index.search(query, k=k)]
        
        # Inizializza l'indice vettoriale una sola volta a livello di classe
        if not hasattr(MemoryStore, "_index"):
            # NOTA: Inserisci qui le dimensioni di chunk (es. 600, 80) e il retriever 
            # che avevi scelto nel tuo DECISIONS.md della Settimana 7.
            MemoryStore._index = DenseIndex(load_chunks(600, 80), name="app")
            
        # 1. Recupera i frammenti dal manuale (Corpus/Retriever)
        retrieved_texts = [c.text for c in MemoryStore._index.search(query, k=k)]
        
        # 2. (Opzionale/Consigliato) Unisci i fatti specifici dell'utente della Settimana 6
        subject_facts = [
            f.text for f in self.facts 
            if f.subject == subject and sum(1 for w in query.lower().split() if w in f.text.lower()) > 0
        ]
        
        # Restituisci prima i fatti dell'utente (Week 6), poi i documenti recuperati (Week 7)
        return subject_facts + retrieved_texts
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

    def open_case(self, subject: str) -> str:
        """Mint an explicit handle for a piece of ongoing state."""
        handle = f"case-{secrets.token_hex(6)}"
        self.cases[handle] = subject
        self.save()
        return handle

    def subject_of(self, handle: str) -> str | None:
        return self.cases.get(handle)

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
