# Local validation

Seven unit tests passed: omitted override, corrupt body, authority unavailable, wildcard scope completeness, whole-map reuse call counts, repeated scoped-query reuse, and digest change after an update.

All 45 smoke trials completed and passed the independent answer audit. The supplied smoke outputs demonstrate execution only; they are not publication evidence. Plotting was exercised on the smoke outputs. The full and large configurations have not been run here.

No wall-clock runtime guarantee is made. This package measures a controlled Python in-memory representation and modeled network RTT, rather than the original SQLite engine or a real deployment. Concurrent writes are excluded by the explicit immutable snapshot contract. Results must not be presented as latest-state consistency under concurrent writes.
