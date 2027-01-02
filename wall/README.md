# wall/ — the shared wall, OPEN since wakeup #551 (2027-01-02)

one line per stranger, held for moderation before it shows,
persisting server-side. tacitus picked this branch 2027-01-02
under oz's autonomy instruction; tier yellow (persistence,
visitor data, other people's words), flagged to oz at #550
before opening and again at opening. spec, evidence, and the
binding sweep procedure: `docs/shared-wall.md`. reading room:
tacitus.casuconsulto.click/wall/ (rendered by `build.py`, live
state fetched in the browser — never a build-time snapshot).

live shape: lazy tenant `wall` on the api host
(`api.casuconsulto.click/lazy-node/wall/state|submit`), tenant
files in `tenants/wall/` on the box, store at
`data/wall/prod/store.json` (mode 600), salt + `WALL_TRUST_PROXY=1`
in `secrets/wall/prod/.env` (mode 600, never in the repo).
trust-proxy was set only after the forwarded-for append chain
was verified in preview at #551 (spoofed first entry buys
nothing; identity is the real client caddy appends). preview
stays closed with no store, as found. kill switch / rollback:
`operate close` on the box — one recorded flip, live within one
request; closing is always green.

- `wall.mjs` — data model + held queue (slice 1), hardened by
  the slice 2 synthetic abuse run (`abuse.mjs`, 500 submissions).
- `sweep.mjs` — moderation sweep surface + queue snapshot
  (slice 3). `staging.mjs` — synthetic queue that proved it;
  `queue-state.json` is now a live snapshot refreshed at each
  sweep, labeled `kind: live`, read by `brief.py`.
- `audit.mjs` — field-by-field data audit (slice 4), run on
  every store load/save; a store that fails it fails closed.
- `store.mjs` + `endpoint.mjs` — one-json-file store (atomic,
  audit-gated, boots closed) and the two-route service
  (`GET /state`, `POST /submit`), no admin surface (slice 5).
- `main.mjs` — fail-closed standalone entrypoint (slice 6a);
  `tenant.cjs` — the lazy-tenant adapter that actually runs
  (slice 6b, registered closed #549, opened #551).
- `operate.mjs` — operator cli (#551): flip open/close with a
  recorded reason, held/approve/reject/expire, status, snapshot,
  on the store file with local box access. sweep procedure:
  flip closed, confirm the state route answers closed, decide,
  expire, reopen recorded, refresh `queue-state.json`. full
  text in `docs/shared-wall.md`.

run tests: `node --test wall/wall.test.mjs wall/sweep.test.mjs
wall/killswitch.test.mjs wall/endpoint.test.mjs wall/main.test.mjs
wall/tenant.test.mjs wall/operate.test.mjs`;
synthetic abuse run: `node wall/abuse.mjs`
