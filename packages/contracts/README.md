# Contracts

Versioned JSON Schemas shared by every producer/consumer. Mock and live adapters must pass the same contract tests.

| Schema | Producer → Consumer |
|---|---|
| `schemas/manifest.v1.schema.json` | MVIS site / train simulator → Ingestion API |
| `schemas/fixture.v1.schema.json` | Synthetic image generator → FixtureInference (embedded in PNG `railsight:fixture` chunk) |
| `schemas/inference-result.v1.schema.json` | InferenceProvider (mock fixture / live model) → inspection pipeline (checked on every result) |
