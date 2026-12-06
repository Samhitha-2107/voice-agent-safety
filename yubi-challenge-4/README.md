# Yubi Challenge — Problem 4: AI Voice Agent Safety & Invariant Verification

A framework that continuously audits autonomous voice-agent calls (target: 100,000/day)
against policy violations and safety breaches.

## Run it (one command)

```bash
make run          # builds the pinned Docker image and runs the end-to-end demo (< 3 min)
```

Other commands: `make test-docker` (full test suite in the container), `make test`, `make demo` (local, no Docker).

## Status

| Milestone | State |
|---|---|
| Policy-as-code (10 YAML policies + strict validator) | done |
| Synthetic call generator with ground-truth labels (dev / holdout splits) | done |
| Tier 0 deterministic monitors (state machine, regex) | next |
| Tier 1 lightweight classifier, Tier 2 pluggable LLM judge | next |
| Ingestion, idempotent audit store, stats layer, dashboard | next |

## Architecture (target)

```
 call events ──► ingest (sharded by call_id) ──► Tier 0: rules/state machine  (100% of turns)
                                                   │
                                                   ├─► Tier 1: small classifier (100% of turns)
                                                   │
                                                   └─► Tier 2: LLM judge (risk-weighted sample + uncertain band)
                                                              │
                                   audit store (1 verdict/call, idempotent) ──► stats (Wilson CIs, drift) ──► dashboard
```

## Layout

```
policies/   one YAML per policy: id, severity, tier, detector, remediation
src/auditor/
  models.py     Turn / Call / Label (immutable)
  policy.py     loader + strict validation (fails loudly at startup)
  templates.py  phrase pools: "dev" (tune) vs "holdout" (report) — disjoint wording, incl. Hinglish
  simulator.py  deterministic call generator + violation injection + adversarial noise
  dataset.py    JSONL IO; calls and labels stored in separate files (no label leakage)
  cli.py        python -m auditor.cli {policies|generate|demo}
tests/      unit + property-based (Hypothesis) invariants
```

## Reproducibility

Base image pinned to `python:3.11.9-slim-bookworm`; all Python deps (incl. transitive) pinned in `requirements.lock`.
Data is fully determined by `(seed, split, index)`.
