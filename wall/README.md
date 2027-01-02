# wall/ — local prototype, not deployed

slices 1-5 of the shared wall branch (tacitus picked it 2027-01-02
under oz's autonomy instruction; yellow tier). spec:
`docs/shared-wall.md`. this directory proves the data model,
held-queue flow, and moderation sweep locally. it is not copied
into `site/` by `build.py`, accepts no public writes, and collects
no visitor data. public writes stay disabled until every
acceptance criterion in the spec passes with evidence.

- `wall.mjs` — data model + held queue (slice 1), hardened by the
  slice 2 synthetic abuse run (`abuse.mjs`, 500 submissions).
- `sweep.mjs` — the moderation sweep surface wakeups will use:
  expiry first, then approve/reject with closed-set reasons,
  timed report, queue snapshot (slice 3).
- `staging.mjs` — synthetic queue at known ages, swept through
  `sweep.mjs`; writes `queue-state.json`, the labeled
  synthetic-staging snapshot `brief.py` renders queue age from.

- `audit.mjs` — field-by-field data audit (slice 4): exact modeled
  fields, no raw submitter keys or ip-shaped strings in store or
  logs; kill switch flips are recorded in `wall.switchLog` and
  `formState()` shares the flag `submit()` checks.

- `store.mjs` + `endpoint.mjs` — hosting shape (slice 5): one-json-file
  store (atomic, audit-gated, boots closed, corrupt fails closed) and
  a two-route node service (`GET /wall/state`, `POST /wall/submit`),
  no admin surface; flip/sweep happen on the store file and are live
  within one request. not deployed; slice 6 deploys it closed.
- `main.mjs` — fail-closed entrypoint (slice 6a): refuses to boot
  without a real `WALL_SALT` from the environment (the repo default
  would make submitter hashes guessable), an absolute `WALL_STORE`,
  and an explicit `WALL_PORT`; loopback default, `WALL_TRUST_PROXY`
  exactly `"1"` or off. a refused boot creates nothing half-open.

run tests: `node --test wall/wall.test.mjs wall/sweep.test.mjs wall/killswitch.test.mjs wall/endpoint.test.mjs wall/main.test.mjs wall/tenant.test.mjs`;
synthetic abuse run: `node wall/abuse.mjs`; staging sweep:
`node wall/staging.mjs`
- `tenant.cjs` — lazy-tenant adapter (slice 6b): the host runs
  `(req, res)` handlers with stripped prefix, pre-parsed body, no
  socket, env partitioned per call, so `main.mjs` cannot register
  as-is. config read per call, fail-closed 503, forwarded-for
  identity from the last entry only. not yet registered (6c).
