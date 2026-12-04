# Problem 4 – AI Voice Agent Safety & Invariant Verification

# Candidate Name: Prethivraj GS

# Institution & Roll Identifier: Madras Institute of Technology ,Anna University

# GitHub Repository Link: https://github.com/PrethivrajGS/yubi-challenge


# Target Commit Hash: 65178be085efed772a2c79c53bf3fc372f911e59 

## 1. Problem Definition

VoiceGuard AI audits completed transcripts at a target volume of 100,000 calls per day. Its goal is to identify financial voice-agent policy violations and preserve auditable evidence with consistent outcomes under retries and concurrency.

## 2. Solution Approach with Use Case

An operator submits a speaker-labelled loan repayment call through the API or dashboard. A rule classifies an agent's request for a bank OTP as UNSAFE, with a policy ID and a turn reference. A paraphrased request may trigger REVIEW. Ordinary repayment guidance can receive SAFE. A rule match takes priority over model output. Review signals preserve uncertainty at the cost of additional manual triage.

## 3. User Interface Design

The React dashboard shows decision counts, recent audits, evidence, finding categories, the policy catalogue, and measured performance. Operators can paste a conversation or upload CSV or JSON.

## 4. System Architecture & Technical Approach

FastAPI validates input. Preprocessing normalizes Unicode, preserves speaker order and recognizes common obfuscations. Versioned regex rules scan agent turns. A one-pass state machine tracks customer consent, outreach opt-out and prompt injection context. Character n-gram TF-IDF produces a sparse matrix. Independent logistic classifiers score ten policies against thresholds selected on validation families. Paraphrase cues provide an additional review signal. A bounded chunk size amortizes vectorization. SQLite WAL permits readers during a serialized write transaction.

## 5. Invariants, Concurrency & Edge Conditions

A successful request has a committed audit for each distinct call ID. Unique keys and a single transaction preserve idempotency and roll back payload conflicts. Rule findings prohibit SAFE. Invalid transcript content and model failures require REVIEW unless a rule already confirms a violation. Evidence uses controlled text and indexed turns, and each audit records policy and model versions. Tests exercise duplicates and rollback, concurrent writes, consent revocation, opt-out, injected instructions, Unicode obfuscation and model failures.

## 6. Empirical Benchmarks & Performance Metrics

Measured on Linux x86-64 with a two-CPU quota, Python 3.12.14, scikit-learn 1.6.1 and SQLite 3.53.1. At 100,000 synthetic calls, one worker took 8.36 seconds and four took 8.53 seconds. One-worker throughput was 11,966 calls/s. The four-worker p95 and p99 were 23.87 ms and 29.53 ms per batch of 256. Both runs persisted all 100,000 calls and reported zero checked invariant failures. Peak process RSS was 132.12 MiB. The workload cycled short synthetic transcripts and excluded HTTP and speech recognition.

The 30-call engineering holdout yielded 80.0% three-way accuracy. With REVIEW and UNSAFE treated as flags, precision was 80.0%, recall 88.9%, F1 84.2% and false-negative rate 11.1%. Two authored violations were missed. These small synthetic samples illustrate measured behavior and were inspected during regression development.

## 7. Trade-Off Analysis & Scalability Limits

Four workers did not increase throughput at 100,000 calls on this host. At ten times the workload, per-call regex and feature extraction consume CPU, while SQLite serializes commits. Use a durable intake queue, process workers, bounded batches, and a partitioned transactional store with a unique call key. Aggregate dashboard counts incrementally. Coverage of implied threats and disclosures remains limited by the authored policies and small training corpus.

## 8. AI Assistance Audit Log

OpenAI Codex wrote and tested the project. Its first rule implementation flagged “I cannot guarantee approval” and “I won't call you again” because the negation guard omitted those auxiliaries. Clause-level regression tests preserve both exemptions and verify that subsequent affirmative violations still trigger findings. See the detailed log in `reports/ai_assistance_log.md`.
