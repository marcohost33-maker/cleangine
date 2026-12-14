# A16 — Local Consumer Engine (2026-12-13)

Trusted local Linux/POSIX; inherited A15c database, native GMP libraries, Python standard library. No server, no network, no target-repository changes. Existing A15c stores work without migration if their runtime identity still matches. Start with `sha256sum -c SHA256SUMS` and `python -ESsB -m unittest -v test_a16`. Optional jsonschema is used only by the structural schema test.

## Workflow
1. Create or resume a store using A15c_README.md. Keep the secret key and latest independently retained head outside the result files.
2. Get the capability registry: `python -ESsB a16_consumer.py registry`.
3. Create a JSON request using `a16_schemas/request.json`. Use the exact canonical claim SHA-256 from the trusted A15c status. The consumer and operation are fixed pairs. Input rational numbers are reduced strings, no floats, no implicit units. A point is `[real,imag]`; a rectangle is `[xmin,xmax,ymin,ymax]`. All values refer to the original matrix coordinates.
4. Execute `python -ESsB a16_consumer.py query --db run.sqlite --key /trusted/key.bin --head LATEST_INDEPENDENT_HEAD --request request.json`. No key or path is accepted inside the request. Exit 2 on failure with a versioned error object on stderr. The output includes an exact request hash, claim hash, certificate/receipt/snapshot hashes, source head and sequence. Store the response only in an appropriately trusted location.
5. `a16_examples/` contains 15 actual request/response examples from three two-epoch stores; ephemeral demo keys were discarded. They are illustrative recorded outputs, not independently authenticatable by their self-hashes. Use the benchmark script to regenerate real local stores and fresh examples.

## Capabilities
- research-engine / area_interval: Lebesgue area interval of the closed 2-norm epsilon-pseudospectrum within the original rectangle.
- q-forge / window_interval: exact area bounds in a subrectangle; closed_window_excluded true only when all touching cells are certified OUTSIDE. False means no such exclusion established; a zero upper area alone does not establish absence of points. No global stability or Lindblad physicality claims.
- liouscope / point_resolvent: point classification on closed cells, equality included. For epsilon>0 INSIDE implies extended resolvent 2-norm >=1/epsilon; OUTSIDE implies <1/epsilon. At epsilon=0, use SINGULAR/NONSINGULAR instead of division. UNKNOWN is not a negative finding. No transient or global bound.
- validator-engine / evidence: recorded evidence and digest lineage, not fresh replay. Does not return proof validity independent of the source store.
- 3d-factory / partition: exact complex-plane cells for visualization; not a 3D geometry solver.

All queries use one A15c pinned transaction and a structural job check; they do not generate or replay a mathematical proof. A15c opens a read-write SQLite connection and uses BEGIN IMMEDIATE; query does not write logical data, may lock or trigger SQLite recovery, not an OS read-only open. Query and supervisor costs are not part of persistent compute budgets. Caller labels are capability selectors, not authentication/ACL. Output self-hash is integrity only, not signature. No key is included. No automatic retry, reanchoring, release or fallback. HMAC and external head requirements and rollback boundary inherited from A15c. `latest_operation` can be FAILED/ABANDONED/RESERVED/RUNNING; `result_is_previous_commit` identifies source outer event versus latest outer event, not necessarily changed math certificate. `fresh_replay=false`, `formal=NOT_RUN`, `release=HOLD` always. Structural JSON Schema is supplemental: strict Python parser enforces duplicates, exact rationals and relational constraints; schema alone does not enforce canonical fractions or authentication.

## Reproduction
`python -B benchmark_a16.py` generates three ephemeral stores and 33 paired read timings, with 15 adapter outputs; overwrites sample evidence files, so run in a separate copy after verifying archive. `python -B -O -m unittest -v test_a16` tests optimized interpreter. The inherited A15c math generation uses existing budgets; no new math kernel. No Lean/FLINT or Windows qualification in this release. No actual consumer repo integration. RELEASE HOLD.
