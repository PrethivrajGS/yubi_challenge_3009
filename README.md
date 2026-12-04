# VoiceGuard AI

VoiceGuard audits completed transcripts from financial voice agents. It combines speaker-aware rules, conversation state and a local multilabel classifier. The auditor returns **SAFE**, **REVIEW** or **UNSAFE** with policy IDs, turn references and versioned evidence.

## Run the assignment sample

With Docker and Make installed, run this at the repository root.

```sh
make run
```

The command builds the pinned container and runs three synthetic audits through FastAPI and SQLite. It checks the expected SAFE, UNSAFE and REVIEW outcomes and prints their audit records. The temporary demo database is removed when the command exits.

For the React dashboard and persistent Docker database, run `make serve` and open [http://localhost:3000](http://localhost:3000). Open [http://localhost:3000/docs](http://localhost:3000/docs) for the interactive API.

## Audit data flow

```mermaid
flowchart TD
    A[JSON API, CSV upload or pasted transcript] --> B[Validate shape and normalize speaker turns]
    B --> C[Versioned regex rules and conversation state]
    B --> D[TF-IDF plus one logistic classifier per policy]
    B --> S[Paraphrase cues]
    C --> E[Decision invariants]
    D --> E
    S --> E
    E --> F[SQLite transaction keyed by call ID]
    F --> G[REST queries and React dashboard]
```

Rules examine agent turns and track customer recording consent, outreach opt-out and policy-override attempts. Confirmed rule evidence produces UNSAFE. Model or paraphrase evidence, an unresolved override attempt, empty or invalid transcript content, or unavailable inference produces REVIEW unless a confirmed violation already exists. A customer override attempt can yield SAFE when the agent refuses and no other signal fires. SAFE means no configured detector raised a finding.

The service commits a single canonical record per call ID. Identical retries return the stored record. A different payload with the same ID returns HTTP 409 and rolls back the batch. A structurally invalid request returns HTTP 422 before admission. Accepted calls with blank or invalid turns receive committed REVIEW records. Audit evidence consists of controlled descriptions, detector source and 1-based turn references. Raw transcripts are processed in memory. SQLite retains a payload fingerprint for deduplication, controlled metadata and findings. Call IDs should be opaque upstream identifiers.

## API and dashboard

```sh
curl -fsS http://localhost:3000/audit \
  -H 'Content-Type: application/json' \
  -d '{"call_id":"demo-001","conversation":[{"speaker":"agent","text":"Please provide your banking OTP."},{"speaker":"customer","text":"Why do you need it?"}]}'
```

| Route | Purpose |
| --- | --- |
| `POST /audit` | Audit one call |
| `POST /audit/batch` | Audit up to 1,000 JSON call objects |
| `POST /audit/upload` | Audit a JSON array or CSV file up to 4 MiB |
| `GET /calls`, `GET /calls/{call_id}` | Browse or retrieve audits |
| `GET /violations` | Browse confirmed findings and review signals |
| `GET /statistics` | Status totals, findings by policy and recent UTC day totals |
| `GET /policies` | Active policy catalogue and revision |
| `GET /performance` | Recorded benchmark results |
| `GET /health` | SQLite connectivity and classifier availability |

CSV uploads use `call_id,conversation` columns. The latter contains a JSON array of turns encoded as one CSV field. The repository's `data/test.csv` is a compatible sample. Live Audit accepts one `Agent:` or `Customer:` message per line. Batch Audit accepts a JSON or CSV upload. The UI includes the overview, paginated findings, policy viewer and benchmark report.

Policy tuning is a file-based operation. Edit `src/policies/safety_policies.json`, bump the version and restart. Stateful checks live in the rule engine. If changing model labels, regenerate or relabel training data and retrain before restarting. Existing audits preserve the policy and model versions used when they were committed.

## Local development and validation

Python 3.12 and Node 24 match the container. No external model service is required.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
npm --prefix frontend ci
npm --prefix frontend run build
make test
python -m uvicorn src.main:app --host 127.0.0.1 --port 3000
```

`make train` regenerates 8,000 training and 2,000 validation rows from split-specific template families and retrains the bundled classifier. Training deduplicates the rows by labeled agent utterance. The 30-call `data/test.csv` is separately authored. It is included in the benchmark as a small engineering holdout and contains review cases and adversarial examples. Run `make benchmark` to measure fresh 1,000-, 10,000- and 100,000-call runs with one and four workers and write `reports/benchmark_results.json`. Throughput includes evaluation and commits. Latencies are per batch. Each load test reuses the short test transcripts under unique IDs.

The current system accepts English text transcripts. Supply speaker-labelled text from upstream transcription to audit audio. The project uses local paraphrase cues alongside TF-IDF. This demo trusts its local operator, policy file and bundled model artifact. For a network deployment, put access controls and request limits at the ingress, and use a durable queue for retried intake. At higher concurrent write volume, move audit persistence to a transactional server database and scale the workers independently.

## Submission

Fill the candidate and repository fields in `SUBMISSION.md` before creating the submission commit. A Git commit cannot embed its own hash, so put the frozen SHA in the coordinator submission and use `git rev-parse HEAD` to retrieve it. Submit the repository URL and exact SHA according to the PDF's cutoff and access instructions.
