# Week 7: a RAG pipeline you can score

Copy this into your `DECISIONS.md` and fill it in.

---

## Week 7

**Run conditions.** embedding model: [EMBED ] | dimensionality: [768 ] | chunk size:
[600 ] | overlap: [80 ] | k: 5 | store: Chroma | date: [2026-10-27] | table from:
[my own index]

### 1. The chunker

size [ 600], overlap [ 80], because [ because chunks that are too small risk splitting the answer across separate boundaries, while chunks that are too large include heterogeneous topics that dilute the semantic precision of the embedding; an overlap of 80 characters (stride of 520 characters) ensures that context across cut boundaries is preserved.].

### 2. The index

[84 ] chunks, [768 ] dimensions, [ 30] seconds for one full indexing run.

### 3. The table

| qid | dense rank | keyword rank | recall@5 | tags |
Q01             1        3      1.00   distractor,superseded
Q02             1        4      1.00   rare-token
Q03             1        3      1.00   easy
Q04             1        1      1.00   vocabulary
Q05            22       24      0.00   multi-document
Q06             1       24      1.00   negation
Q07             1        5      1.00   easy
Q08             1        1      1.00   numeric
Q09             1        1      1.00   distractor
Q10             1        1      1.00   easy
Q11             1        3      1.00   easy
Q12  unanswerable        -         -   unanswerable


### 4. Good pipeline, or easy task?

[Ten of eleven questions rank the gold chunk first. Say which of the two
that is evidence for. One sentence, and be honest.]
Ten of eleven questions ranking the gold chunk first is evidence that the task is easy: the queries map directly to single chunks inside a small 84-chunk corpus without strong competing distractors, whereas a genuinely difficult task requiring multi-document synthesis (Q05) immediately overwhelms the system.

### 5. The question that fails on both

Question: [Q5 ]. Dense rank [ 22], keyword rank [ 24].

Why it fails:

[The question carries the multi-document tag because the required information is split across separate documents; a single retrieved chunk cannot provide the complete answer, and without cross-document query routing both retrievers rank unrelated single sections ahead of it.]

Would any chunk size fix it? [no ], because [because chunking operates strictly within individual document boundaries and cannot mechanically merge two distinct documents into a single chunk. ].

### 6. The gold-set correction

The note said: [A rare exact token (RB-1140b) is where dense retrieval loses and keyword search wins. ]

My measurement said: [ Dense retrieval ranked the gold chunk first (rank 1), whereas keyword search placed it at rank 4 because crude term overlap was overwhelmed by common query words in unrelated chunks.]

The corrected note:

[Q2 with the rare token is suppose to be better with keywords, but not in this example, that is because, in the previous 3 anwesore finded there were more continuous and similar words to the question, while on the right anwesore there was only the document number, and the system had no way to realize that that was the important part just by the keywords]

[What it cost you to find this: one measurement. What it would have cost to
not find it: a stretch exercise built on a false premise, and a term in
which nobody noticed.]

finding it, costed putting print for every chunk and watching why it took the wrong anwesore,
not finding it would have costed at a level of precision of the model

### Deferred

[Anything you did not get to, and why.]
