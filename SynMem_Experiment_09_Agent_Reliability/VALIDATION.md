# Validation performed during package creation

- Python source compilation and unit tests: passed (persistent sessions, retrieval, actual local tool insert, stale retrieval and 8-bit toy collision).
- Local smoke with 4 scenario blocks, 5 faults and 2 methods: 40/40 rows. Analysis audit passed. This deterministic diagnostic is excluded from model evidence.
- Separate commitment diagnostic: 90 timing rows, compact toy identifier collision accepted by identifier-only agreement, independent body commitment rejected the changed canonical body.
- Official upstream source and bridge code copied from the E8 study; the linked Go build and native smoke must be run on the target machine. This environment does not have the required Google Go compiler. No API key was used and no LLM evaluation was performed. Do not treat the local smoke as the E9 study result.
