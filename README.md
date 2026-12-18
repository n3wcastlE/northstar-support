# Northstar Support

Northstar drafts customer replies from store policies and routes exceptions to a human reviewer. It runs locally on a laptop with 16 GB of RAM using Python, FastAPI, SQLite FTS5, React and Qwen3 1.7B. All customer messages and policies in the demo are fictional.

**[Run the demo](docs/DEMO.md) · [Read the 50-question experiment](docs/COMPARISON.md) · [Inspect the measurements](docs/paired-metrics.json)**

## What the experiment found

I compared 100 drafts on 50 synthetic support questions using the same model with and without policy retrieval. Given the correct category, the search returned the expected document in **46 of 50 cases**. Median time per draft increased from **0.75 s to 1.38 s** on CPU.

One failure changed the application. The model retrieved the right policy and still recommended a board rated for 105 kg to a customer carrying 118 kg. The inbox now checks explicit loads against the cited limits and routes conflicts to a specialist. [See the regression tests](tests/test_comparison.py).

The project includes **30 automated tests** and offline review forms. In a separate [single-evaluator AI review](docs/AI-REVIEW.md), the evaluator preferred the retrieval draft in 27 of 50 pairs and rejected both in 20. No human ratings have been collected.

## What it does

Submit a customer message, inspect the AI classification and retrieved evidence, then review the reply or handle the specialist handoff. Approval saves a response in a local outbox. **No external email is sent.** The app has an inbox, knowledge document editor, audit log, conversation view, editable drafts, an outbox and a golden-set results view.

The system uses a real local language model through Ollama. It does not silently substitute canned answers when the model is unavailable: failed requests are shown in the audit log and can be retried up to three attempts. Python-only rules handle some obvious escalation cases before inference.

## Architecture

- Local Qwen3 1.7B inference through Ollama, with Pydantic-validated JSON outputs.
- SQLite storage with FTS5 lexical retrieval and transactional duplicate protection.
- A local JSON/EML inbox and a request form for repeatable demonstrations.
- A loopback-only FastAPI server.
- The React dashboard uses vendored React 18 assets, so Node, a frontend build and a CDN connection are not needed to run it.
- Explicit human review and a local outbox for approved replies.

Messages move through classification, knowledge retrieval, drafting, Python validation and human review. Retrieval is implemented in application code using lexical search. Model decisions, evidence snapshots, token counts and latency are recorded for inspection.

## Requirements and cost

Python 3.12, Ollama, and disk space for the runtime and model. Prepared for a Windows laptop with an i5-11400H, 16 GB RAM and RTX 3050 Laptop 4 GB. The selected quantized model download is about 1.4 GB; actual memory use also includes context and the runtime.

No subscription, paid API, credit card, rented server or cloud account is required. Internet is needed initially to download dependencies and the model. Once those downloads are complete, the core app can run offline. Electricity, hardware, disk space and an internet connection are still your own resources. The project is a local demonstration, not a free always-on public hosting service.

CPU inference is the validated default (`SUPPORT_GPU_LAYERS=0`). CUDA model loading succeeded on this laptop, but inference stalled in the preparation session; CPU generation worked. To try GPU offload in your own terminal, set `SUPPORT_GPU_LAYERS=-1` in `.env`, restart the app and rerun the golden set. Do not assume the GPU mode has been validated.

## Windows quick start

1. Install Python 3.12 and [Ollama for Windows](https://ollama.com/download/windows) if they are not already present.
2. Open PowerShell in this project folder and run:

```powershell
.\setup.ps1
.\start.ps1
```

The launcher reuses a local Ollama service, or starts an available portable copy. It pulls `qwen3:1.7b` if missing, then starts the dashboard at **http://127.0.0.1:8000**. Leave the terminal running. Press Ctrl+C to stop the processes started by the launcher. An independently started Ollama service is left running.

If local script execution is restricted, use Python directly; changing system execution policy is unnecessary:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
ollama pull qwen3:1.7b
.\.venv\Scripts\python.exe scripts/start.py
```

For macOS/Linux, create `.venv` with `python3`, install the same requirements using `.venv/bin/python`, start Ollama, then run `.venv/bin/python scripts/start.py`.

## Demo walkthrough

1. Open the dashboard and check that the model indicator is connected.
2. Select **Find the right board**, then **Process request**. Inspect the classification, source documents, response and token/latency trace.
3. Edit the response and choose **Approve locally**. Open **Outbox** to see it; no email was delivered.
4. Submit **Refund request** or **Prompt injection** from the scenario menu. Inspect the specialist handoff.
5. Edit a policy from **Knowledge** and process a new relevant question. Existing drafts retain the evidence snapshot used when generated.
6. To continue a conversation, use its thread ID in the new request form. While a thread awaits a specialist, new messages are recorded without the AI reclaiming it. Approving a human reply marks it answered.

## Local mailbox

Place `.eml` or JSON files in `data/inbox/`, then run:

```powershell
.\.venv\Scripts\python.exe -m app.poller
```

Use `--once` for one scan. Files remain on disk; unique message IDs prevent reprocessing. Example JSON:

```json
{"message_id":"demo-001","thread_id":"thread-001","sender":"customer@example.com","subject":"Board sizing","body":"I weigh 90 kg. Which board should I choose?"}
```

EML import respects message references, automatic-message headers and attachments. Only plain text is processed; HTML-only messages and attachments require manual review. There is no Gmail connection in this edition.

## Testing

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m evals.run
```

Unit/integration tests use a fake model and verify application rules, duplicate claims, ownership, failure recovery, evidence checks, local approval, mailbox parsing and HTTP boundaries. They do not measure LLM quality.

The separate real-model golden set uses 18 synthetic messages: product questions, return/shipping policies, escalation, injection, attachments, automatic messages and Ukrainian/Polish questions. It checks action, selected category, evidence, selected answer facts, and a lightweight script/diacritic check for Ukrainian and Polish replies. The cases were used for prompt tuning; they are not a held-out test set. Results are saved to `data/eval-results.json`. This is a small behavioral benchmark, not a comprehensive semantic, multilingual or security evaluation. A compact model can still fail.

## Storage and configuration

The default database is `data/support.db`. Editing a knowledge document changes the database; the JSON seed files are imported only for a new database. Back up `data/` to preserve local work. No real credentials are needed. Optional settings are in `.env.example`.

Install Ollama and download the model on each new machine. The repository excludes model weights, runtime binaries, private review keys and local ticket data.

## Boundaries

- All drafts require review. Evidence IDs prove which documents were selected, not that every generated sentence is correct.
- Regex guards and model classification do not guarantee prompt-injection resistance. Local operator data is still sensitive; do not expose this demo on a public interface.
- The HTTP server binds to loopback. Host validation and a per-process request token reduce unwanted cross-site writes; there is no multi-user authentication or role system.
- A process-wide lock serializes model requests in one worker. Run one API worker and one mailbox scanner at most; use the scanner and dashboard sequentially for a demo. This is not a distributed queue.
- If a process crashes after claiming a message, the processing event needs operator recovery. There is no automatic stale-lease recovery or delivery guarantee.
- Store policies are made up for demonstration and are not legal or product-safety advice.
- Ukrainian and Polish examples have lightweight script checks, not fluency grading. The compact model can produce awkward wording; multilingual drafts need human editing. Pre-model escalation acknowledgements currently use an English template.
- No live order lookup, payments, refunds, carrier API, real email delivery or background cloud hosting is implemented.
- `compose.yaml` is an optional CPU Docker setup; GPU Docker deployment has not been validated. Native Windows launch is preferred for this hardware.

## Third-party components

React and React DOM 18.3.1 are vendored with their MIT license notices in `dashboard/vendor/`. Qwen3 and Ollama have their own upstream licenses. Model weights and runtime binaries are not redistributed in the source archive.
