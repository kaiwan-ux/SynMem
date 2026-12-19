# Pre-delivery validation (development only)

- Original v2 source SHA-256 identities match archived E01–E05 identities.
- Four unittest tests passed: fixed native small-snapshot parity (including fallback flags), blocked reads for every method, canonical gate, frozen policy, invalid authoritative payload rejection.
- 42-row smoke test completed and structural audit passed; 23 exact, 19 deliberate refusals, 0 wrong releases.
- 96-row pilot completed and structural audit passed; 83 exact, 13 deliberate refusals, 0 wrong releases; 0 execution-error events.
- The pilot includes sparse, overloaded, same-cardinality stale and blocked-payload paths. These are internal development results, not publication evidence or a substitute for the user's full main run.
- Main and large runs are not executed here. Do not infer their performance from pilot timing.
