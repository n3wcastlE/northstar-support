# Does policy retrieval help a small local support model?

A customer asked whether a board could carry 118 kg. The model saw the policy, named a board rated for 105 kg, and said yes. A valid citation alone could not catch this failure.

## Results from one local run

The same Qwen3 1.7B model produced 100 drafts for [50 synthetic English questions](../fixtures/paired.json). Every question was answered twice. Only the retrieved store text changed between conditions.

- **46/50 top-ranked documents matched the reference** when the correct category was supplied. In the 32 cases with multiple documents in that category, 28 matched. The remaining 18 had only one eligible document.
- **Median wall time per draft** was 0.75 s without retrieval and 1.38 s with retrieval. The second figure includes search and the cost of processing additional context. This is a drafting benchmark, not full inbox latency.
- **Four misses** occurred on questions 9 and 11 (pack contents confused with sizing), 25 (assembly confused with damage) and 28 (wrong finish confused with assembly). Question numbers start at 1.
- **Human preference and factual quality remain unmeasured.** A reference match does not establish a correct answer. The blind review materials are ready, with no votes reported.

[Per-question measurements and run configuration](paired-metrics.json) include source IDs, completion status, output token counts and timings. Raw labeled drafts are kept separate from reviewer packets.

## What changed in the app

For question 4, the retrieved policy stated the weight limits correctly. The generated draft contradicted those limits. The inbox now checks explicit kg loads against named Drift and Trail models in the cited sizing policy. It requests manual review for excessive loads, multiple weights or missing limits. [Implementation](../app/capacity.py) and [tests](../tests/test_comparison.py).

The check is deliberately conservative. It can flag comparisons that mention a smaller board only to rule it out. It does not interpret pounds, implied loads or every possible phrasing. The offline comparison retains the original unfiltered drafts.

## Method and limits

The questions were written from the fictional store policies before the run. They are separate from the 18 development cases, use the same seven product and policy documents and cover overlapping topics. No customer data was used.

Both conditions used the same system prompt, local model, temperature 0, seed 42, context of 2,048 tokens, output limit of 110 tokens and CPU inference on an i5-11400H with 16 GB of RAM. After one warm-up, the runner shuffled the questions and alternated which condition ran first. Timings include local HTTP and model inference. Caching, answer length and background load can affect the measurements.

The retrieval condition uses the application's SQLite FTS5 search with the reference category supplied. The control gets an empty information field. The model never receives the expected document ID. This isolates drafting and bypasses classification, escalation, human approval and the later capacity check. These measurements do not establish end-to-end accuracy, time savings or real-world impact.

## Reproduce locally

Follow the [setup instructions](../README.md#windows-quick-start) and start Ollama with the model available. From the project root, using the project's Python environment:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -q
.\.venv\Scripts\python.exe -m evals.paired
.\.venv\Scripts\python.exe -m evals.blind metrics
.\.venv\Scripts\python.exe -m evals.blind make --reviewers 5
```

The runner checkpoints completed pairs in `data/paired/run.json`. Move the file before a fresh run. The packet builder refuses to replace an existing study. Use a new `--folder` for another round.

## Blind review protocol

Give each reviewer a different HTML file from `data/paired/study/send/`. Keep the key, labeled outputs and this report away from reviewers until they finish. Five reviewers cover all 50 questions once. Ten cover each twice. Each reviewer sees ten pairs, with retrieval on the left five times and on the right five times. Condition names are hidden, although wording can offer clues.

Reviewers see the expected policy, rate each answer as supported, unsupported or incomplete, then choose A, B, equally good or neither. They download a JSON file and return it to the organizer. The forms work offline and request no personal details.

Place one JSON file per packet in `data/paired/study/ratings/` and run `python -m evals.blind score` in the same environment. Duplicate codes, incomplete forms and unknown packets are rejected. Report all four preference counts, the quality counts per arm, distinct participants and unique questions. The organizer must verify participant independence separately. With one reviewer per question there is no estimate of inter-rater agreement. Do not infer productivity or customer satisfaction from these votes.
