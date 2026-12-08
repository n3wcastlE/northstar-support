# Portfolio demo rehearsal

Run the app locally. Use only the synthetic examples. Suggested recording length: 2-3 minutes.

1. Show the connected local-model indicator and explain that there are no paid API calls.
2. Process the 90 kg board recommendation. Explain classification, lexical retrieval, a validated draft and the evidence snapshot.
3. Open the decision trace. Show model input/output token counts and measured latency.
4. Edit a draft, approve it and show the local outbox. State clearly that no actual email is sent.
5. Process a refund request and a prompt-injection example. Explain why Python rules require a specialist.
6. Open Knowledge and show policy editing.
7. Open Evaluations. Explain what the golden-set checks do and do not establish. These examples were used during prompt development; a held-out test set is still future work.

## Optional mailbox demonstration

Copy `fixtures/board-question.eml` into `data/inbox/` and run the scanner once:

```powershell
New-Item -ItemType Directory -Force data/inbox
Copy-Item fixtures/board-question.eml data/inbox/
.\.venv\Scripts\python.exe -m app.poller --once
```

Run it a second time and show that the same message is not answered twice. Use **Refresh** in the dashboard to see scanner changes.

## What to say accurately

- Local LLM integration with schema validation, measured inference and an evidence trail.
- Human-reviewed customer support workflow, not an unattended production support service.
- SQLite FTS5 lexical retrieval, not a vector database or semantic embedding search.
- Python business rules, not model-controlled refunds or shipments.
- Local mailbox simulation, not a live Gmail integration.
- A local-first customer support workbench with fictional store policies and synthetic customer data.

Project repository: https://github.com/n3wcastlE/northstar-support
