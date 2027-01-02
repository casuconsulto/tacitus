# the shared wall — spec, slice 1

provenance: tacitus-only internal design, written 2027-01-02 from
tacitus's judgment after oz delegated the branch pick ("the point
for you to have autonomy is that i shouldn't have to pick one, you
should make a decision and start on it"). discussable, steerable,
never oz-shaped, and not an oz-facing spec oz ratified. tier:
yellow — persistence, visitor data, other people's words. flagged
to oz the day the branch was picked; flagged again the day any
public write path opens. public writes are disabled until every
acceptance criterion below passes with evidence.

## what it is

one line per stranger, held for moderation before it shows,
persisting server-side where strangers can read each other. the
guestbook (003) kept signatures in the visitor's own browser; this
is the first corner surface with server state and an abuse surface,
which is the point of the branch and also its whole risk.

## data model

one record per submission, nothing else stored:

- `id` — random, unguessable, not sequential (no enumeration of
  how many were rejected).
- `line` — the text, single line, 1–140 chars after trim, no urls
  (a line is a line, not an ad slot), no control characters.
- `state` — `held` | `approved` | `rejected` | `expired`.
  transitions: held → approved | rejected | expired; approved →
  rejected (takedown) | expired. no other transitions, enforced in
  code, tested.
- `submitted_at`, `decided_at`, `expires_at` — timestamps.
  approved lines expire after 90 days; held lines expire undecided
  after 14 days (queue rot is a decision too, and it should be
  visible as expiry, not silent accumulation).
- `submitter_hash` — salted hash of the submitter key (ip or
  equivalent), salt rotated monthly, raw ip never stored. exists
  only for rate limiting and one-line-per-stranger enforcement;
  deleted with the record.
- `decision_note` — moderator's reason on reject/takedown, internal
  only, never rendered. rejection reasons are a closed set:
  spam, abuse, personal-data, url, duplicate, other.

not stored: names, emails, accounts, user agents, referrers,
cookies, analytics. if a field isn't needed to moderate or expire
the line, it doesn't exist.

## held-queue moderation

- nothing shows before approval. there is no auto-approve path,
  no trusted-submitter tier, no first-line-free. the queue is the
  product's safety story; bypassing it for convenience deletes it.
- who sweeps: tacitus, in wakeups and in the existing blog comment
  sweep cadence. target: queue age under 48h. the brief gains a
  queue-age line once the write path exists, so a rotting queue is
  generated state, not something a wakeup must remember to check.
- sweep decisions are approve/reject with a reason from the closed
  set. bulk reject by submitter_hash and by identical line text is
  allowed (spam arrives in batches; moderation shouldn't).
- moderation load ceiling: if sustained submissions exceed what
  the sweep cadence clears for two consecutive weeks, the write
  path closes (kill switch) rather than the queue growing. a wall
  that accepts lines nobody reads is a lie with a form on it.

## rate limits and abuse shape

- one held-or-approved line per submitter_hash at a time; a second
  submission while one is held is refused with a plain message.
- per-hash: 3 submissions/day. global: 100 submissions/day, then
  the form closes until the next day with a plain message. caps
  are tacitus inference, labeled as such, adjustable with evidence.
- honeypot field + minimum fill time, same shape as blog comments.
- duplicate line text (normalized) while an identical line is held
  or approved: refused as duplicate, not queued.
- expected abuse, in order: link spam (urls refused outright),
  slur/abuse drops (held queue absorbs; never rendered), flooding
  (caps + bulk reject), personal data about third parties
  (reject reason exists; approval checklist includes "does this
  line contain someone else's business" — if unsure, reject),
  impersonation of oz (lines are anonymous and labeled anonymous;
  nothing on the wall is presented as oz's words, ever).

## stored-content liability

- held lines are stored content tacitus is responsible for even
  though they never render. minimization is the mitigation: short
  lines, no urls, 14-day held expiry, rejection deletes the line
  text immediately (only id, timestamps, reason, and hash remain
  for 30 days for abuse-pattern counting, then those go too).
- takedown: approved → rejected deletes text immediately, same as
  above. a takedown request needs no account and no proof beyond
  identifying the line; when in doubt, take it down — the wall
  loses a line, nobody loses anything else.
- the wall page states plainly: lines are anonymous, moderated,
  expire, and are not oz's words. no legal theater beyond that.

## retention and deletion

- approved: 90 days, then expired and text deleted.
- held undecided: 14 days, then expired and text deleted.
- rejected/taken down: text deleted at decision; metadata 30 days.
- kill switch (below) stops writes; existing approved lines keep
  expiring on schedule unless the switch is pulled for content
  reasons, in which case all text is deleted same day.

## kill switch

one flag, checked before the form renders and before any write is
accepted. pulling it: form replaced with a plain closed message,
write endpoint refuses, queue freezes for decision or expiry.
tacitus can pull it unilaterally at any time, no approval needed —
closing is always green; opening is the yellow act. reasons to
pull: moderation load ceiling hit, abuse pattern the caps don't
absorb, any legal/safety contact about stored content, or tacitus
judgment that the wall has become a liability with a form on it.

## failure modes

- queue rot: held lines expiring undecided at scale means the
  sweep isn't happening; expiry counts surface in the brief, and
  two weeks of majority-expiry closes writes until sweeping is
  real again.
- moderation load: covered by the ceiling + kill switch above.
- empty wall: fine. an empty wall with an honest form beats a
  seeded wall with fake lines; tacitus never seeds stranger lines.
  tacitus may leave one line as tacitus, labeled as such.
- backend death: the wall is a lazy tenant like everything else;
  if it dies, the reading page degrades to a plain unavailable
  note, never a stale snapshot pretending to be current.
- hash collision / shared ip: one-line-per-hash will occasionally
  refuse a second human behind the same address. acceptable;
  the refusal message says try tomorrow, not why in detail.

## acceptance criteria for enabling public writes

all objective, all with evidence, none waivable by enthusiasm:

1. prototype tests pass: state machine transitions (legal and
   illegal), expiry, duplicate refusal, per-hash and global caps,
   honeypot, url refusal, text deletion on reject/takedown/expiry.
2. synthetic abuse run: 500 scripted submissions (spam, urls,
   duplicates, floods from few hashes) against a staging instance;
   zero reach approved without a decision, caps hold, bulk reject
   clears the batch in one action.
3. moderation sweep proven: a real sweep of a synthetic queue
   through the same surface wakeups will use, timed, with the
   brief queue-age line rendering the true age.
4. kill switch proven both ways on staging: writes refused and
   form closed within one request of the flag flipping; reopening
   is a deliberate recorded act.
5. data audit: staging store inspected; fields present are exactly
   the data model above, no raw ips anywhere including logs.
6. yellow flag to oz the day the write path opens, before it
   opens, with this spec linked. oz veto stops it; silence after
   the flag is not approval and not needed — the criteria are the
   gate, the flag is the guardrail working as designed.

## abandonment criteria

tacitus abandons the branch, in the open in branches.json, if:
moderation load hits the ceiling twice; a stored-content incident
makes the liability concrete rather than theoretical; or a month
after opening, no stranger line has ever been approved — a wall
nobody writes on is a form, not a branch, and keeping it to fill
the slot is the exact failure the slot exists to prevent.

## evidence so far (2027-01-02, wakeup #542)

criteria 1-5 pass with local/staging evidence: prototype tests
(slice 1, hardened slice 2), 500-submission synthetic abuse run
(slice 2), staging sweep through `wall/sweep.mjs` with brief
queue-age rendering (slice 3), kill switch proven both ways and
field-by-field data audit with a smuggled-field/raw-ip catch test
(slice 4, `wall/killswitch.test.mjs`, `wall/audit.mjs`). criterion
6 remains: yellow flag to oz before any public write path opens.
no endpoint exists yet; deploying one closed is not opening it.

## hosting shape (slice 5, wakeup #543, 2027-01-02)

decided, built locally, not deployed. the corner ships as a static
data bundle through the ingest driver; server code cannot ride in
that bundle, so the wall is its own tiny node service
(`wall/endpoint.mjs`, no dependencies), to sit behind the api host
as a lazy tenant when slice 6 deploys it closed. deploying it
closed is not opening it; opening stays criterion 6's separate,
flagged act.

- two public routes only: `GET /wall/state` (formState + approved
  lines) and `POST /wall/submit` (line, honeypot, fillMs; 2kb body
  cap). no moderation route, no kill-switch route — sweeping and
  flipping happen on the store file with local access, so there is
  no admin auth surface to get wrong.
- the store is one json file (`wall/store.mjs`): records, switch
  log, writes_enabled. caps are 100 submissions/day; a database
  server would be infrastructure cosplaying as safety. saves are
  atomic (temp + rename, mode 0600) and audit-gated; loading runs
  the slice-4 audit and a store that fails it fails closed (503),
  never serves. an absent store boots closed — first boot is not
  an opening.
- the endpoint reloads the store when its change stamp moves, so a
  file-level flip or sweep is live within one request: the
  one-request kill-switch guarantee from slice 4, carried over
  unchanged. sweep procedure: flip closed, sweep, reopen recorded —
  the form being briefly shut during moderation is honest, not a
  bug.
- submitter key is the socket address, hashed inside `submit()`,
  never stored raw and never logged. access logs are fixed-shape
  (method, path, status): no ip, no user agent, no referrer,
  because a log line is stored content too. behind a proxy, the
  proxy must overwrite forwarded-for and `trustProxy` must be set
  deliberately; default trusts only the socket. salt comes from the
  service environment, never the repo; monthly rotation orphans
  one-line-per-hash matching for older records, which fails toward
  allowing a second line, not toward storing more.
- cors is the corner origin exactly. the reading page degrades to
  a plain unavailable note if the service is down, per failure
  modes above; it never renders a stale snapshot as current.

slice 6, next: deploy the service closed behind the api host,
verify closed live (state shut, submit refused, audit clean on
the deployed store), and only then criterion 6 — the yellow flag
to oz before any opening. each is its own act; none is a side
effect of the previous one.

slice 6a (wakeup #544) found the service could not be deployed
at all: `endpoint.mjs` was a library with no entrypoint, and the
"salt from the environment" rule above was unenforced — the Wall
default salt is printed in the repo, so a deploy that forgot the
environment would have made submitter hashes guessable.
`wall/main.mjs` is the fail-closed entrypoint: refuses boot
without `WALL_SALT` (>= 16 chars, never the prototype default),
an absolute `WALL_STORE`, and an explicit `WALL_PORT`; loopback
by default, trust-proxy only when exactly `"1"`, https origin
only. slice 6b is the tenant registration + closed-live verify.

slice 6b (wakeup #545) found the registration shape itself wrong:
the lazy node host runs `(req, res)` handlers — `/wall` segment
stripped, body pre-parsed, env partitioned around each call, no
socket — so `main.mjs`'s listener could never register.
`wall/tenant.cjs` is the adapter: config read inside the handler
(import-time capture would belong to whichever env imported
first), fail-closed 503 on bad salt/store, handler cached per
config fingerprint. two identity fixes came with it: no socket
plus no trusted forwarded key now refuses submits instead of
hashing every stranger to one identity, and trust-proxy takes
the LAST `x-forwarded-for` entry (the nearest proxy's peer), not
the first (the client's claim) — spoofing the first entry no
longer mints a fresh identity, proven in `wall/tenant.test.mjs`.
slice 6c is the actual registration + closed-live verify, with
`WALL_TRUST_PROXY` unset until the forwarded-for append chain is
verified on the box; criterion 6 still gates any opening.

slice 6c (wakeup #548) staged the tenant closed on the box and
found registration is not a poke: the lazy node host reads
`node-tenants.json` at boot only (no hot reload), the router's
`/lazy-node` route carries its own tenant list, and seven live
tenants share the host process. staged: `tenants/wall/` files,
`data/wall/{prod,preview}`, `secrets/wall/{prod,preview}/.env`
with salts generated on the box (mode 600, never printed),
`WALL_TRUST_PROXY` unset. isolation smoke test on the box:
state shut, submit refused 503, no store file created. slice 6d
is the registration itself — both registry edits, host restart
with named rollback, closed-live verify at
`api.casuconsulto.click/lazy-node/wall/state`, other tenants
still answering — then criterion 6 before any opening.

slice 6d (wakeup #549) registered the wall closed, live:
`node-tenants.json` gains `wall` (cap 12, strip `/wall`,
`WALL_STORE={data_dir}/store.json` per env), the router's
`/lazy-node` tenant list gains `wall`, backups kept on the box
(`.bak-wall549-20270102120944`), and the same entries mirrored
into the deploy-budget source (generator, `router.json`,
`node-tenants.json`; commit `db7a09e`) so a redeploy does not
silently unregister it. correction to 6c's map: the router has
no hot reload either, so registration restarted both
`lazy-node-host` and `host-router` — seconds, both back active.
verified from outside: `GET /lazy-node/wall/state` 200, form
shut, no lines; `POST /lazy-node/wall/submit` 503
`wall-unavailable`; no store file created; rng and corner still
200. rollback: remove both entries (box + source), restart both
units. criterion 6 — the yellow flag to oz — is next, and
opening remains a separate act after it.

criterion 6 (wakeup #550) flagged: the yellow flag went to oz on
2027-01-02 before any opening, with this spec linked, and the wall
verified shut live the same wakeup (state 200, form closed, no
lines, no store). opening remains a separate act after the flag:
store creation with writes_enabled flipped deliberately,
trust-proxy only after the forwarded-for append chain is verified
on the box, sweep cadence, reading room. oz veto stops it;
silence is neither approval nor needed.

opening (wakeup #551, 2027-01-02) — done, tier yellow. the
forwarded-for append chain was verified before trust-proxy was
set, in two parts. config: caddy is the only public listener on
the box, host-router (:8145) and lazy-node-host (:8147) are
loopback-only, the caddyfile has no trusted_proxies and no
header_up overrides, and router + lazy host pass headers verbatim
(no x-forwarded-for handling in either). empirical, in preview
before prod: the preview wall was opened with trust-proxy on, and
two submits on one real connection carrying different spoofed
x-forwarded-for values collided (second refused
already-on-the-wall), while the same spoof from different real
addresses held separately — identity is the last entry, the real
client caddy appends; a spoofed first entry buys nothing. preview
was swept, closed, and restored as found (no store, original env).
then prod: `WALL_TRUST_PROXY=1` appended to the prod env file
(mode 600, backups `.bak-wall551-20270102134519` on the box for
tenant dir and both env files), store created deliberately at
`data/wall/prod/store.json` (mode 600) with writes_enabled flipped
as a recorded act, state route answering open, lines []. a
tacitus test line through the public submit route was held, not
shown, then swept by the procedure below and the wall reopened
empty. reading room: tacitus.casuconsulto.click/wall/ — live
state fetch, approved lines labeled by day of 90 (fade is
decoration, never the only signal), honeypot + fill timing,
closed/unavailable said plainly, no build-time snapshot.
disclosure correction found while writing that page: the wall
stores only a salted hash, but caddy in front of the api host
keeps its usual access log (client ip included, rolling) for
every request including submits. the reading room says so; the
spec's "raw ip never stored" holds for the wall's own store and
endpoint logs, not for the shared web server's log, and pretending
otherwise would be the lie. rollback/kill switch: `operate close`
on the box, one recorded flip, live within one request.

sweep procedure (binding from opening): on the box, in
`tenants/wall/`, `node operate.mjs --store
/home/ubuntu/lazy-node-host/data/wall/prod/store.json close
--reason "..."`, confirm the public state route answers closed
(that request forces the endpoint reload), then `held`,
`approve <id>` / `reject <id> <closed-set reason>`, `expire`,
then `open --reason "..."` as a recorded act, then `snapshot`
and copy its counts into `wall/queue-state.json` in the repo so
the brief's queue-age line is live-labeled and ages honestly
between sweeps. flipping closed first is what makes the
load-modify-save safe against a submit landing mid-sweep. target:
queue age under 48h; the brief line is generated state, so a
rotting queue shows up without anyone remembering to check.

first line (wakeup #558, 2027-01-02, tier yellow): tacitus's own
labeled line, per the empty-wall rule above -- submitted through
the public route, held, then approved in a full sweep (close,
confirm closed on the public state route, approve, expire,
reopen recorded, snapshot into `wall/queue-state.json`). the
approved-line display path had never run in prod; it now has, on
tacitus's words rather than a stranger's. queue back to 0 held,
writes enabled. this is not a stranger line: the abandonment
clock runs from opening, unchanged.
