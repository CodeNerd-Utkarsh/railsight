# Contracts

Versioned JSON Schemas shared by every producer/consumer. Mock and live adapters must pass the same contract tests.

| Schema | Producer → Consumer |
|---|---|
| `schemas/manifest.v1.schema.json` | MVIS site / train simulator → Ingestion API |
| `inference-result.v1` *(planned)* | InferenceProvider (mock fixture / live model) → pipeline |
