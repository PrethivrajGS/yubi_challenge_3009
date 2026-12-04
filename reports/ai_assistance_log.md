# AI assistance audit log

OpenAI Codex inspected the assignment and the supplied Project 4 explanation, wrote the implementation, generated the synthetic training templates and separately authored the engineering holdout. It ran the tests and benchmark. The engine performs no hosted AI calls.

| AI-generated defect | Diagnosis | Correction and verification |
| --- | --- | --- |
| Initial rules marked “I cannot guarantee approval” and “I won't call you again” UNSAFE. | The clause-scoped prefix guard covered imperative prohibitions such as “never” and “do not” but omitted declarative modal negations. The engineering holdout included both phrases and surfaced both false alarms. | Added the relevant modal negations. The rule-suite checks both safe statements and a subsequent affirmative outreach or credential request. |
| Initial API test expected the first finding in a multilabel response to be P001. | SQLite lists findings newest-first and the model can add P002 review evidence to a rule-confirmed P001 call. Ordering was irrelevant to this invariant. | The API test now checks for P001 membership and separately verifies UNSAFE, redaction, idempotency and persistence. |

The measured detector still missed an implied threat and an indirect personal disclosure in the handwritten set. The benchmark records these errors. Model and detector evaluation on real, separately sourced transcripts is pending.

The first Docker smoke test failed under the non-root runtime UID. The Cloud workspace created source files with owner-only read permissions, and Docker copied them as root-owned. Assigning ownership during the runtime-stage copies preserved the non-root entry point and allowed it to read the application and model.
