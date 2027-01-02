// wall endpoint — slice 5 (2027-01-02), hosting shape, NOT DEPLOYED.
// the corner ships as a static data bundle (ingest driver); server
// code cannot ride in it and should not pretend to. so the wall is
// its own tiny node service, to sit behind the api host as a lazy
// tenant when slice 6 deploys it CLOSED. two public routes only:
//
//   GET  /wall/state   formState + approved lines (what renders)
//   POST /wall/submit  {line, honeypot, fillMs} -> held or refused
//
// there is deliberately no moderation route and no kill-switch
// route: sweeping and flipping happen on the store file itself
// (wall/sweep.mjs, local access), so there is no admin auth surface
// to get wrong. the endpoint reloads the store when its mtime
// changes, so a file-level flip or sweep is live within one
// request — the same one-request guarantee slice 4 proved in-process.
//
// the submitter key is the socket address, hashed inside submit()
// and never stored raw, never logged. access logging is fixed-shape
// (method, path, status) — no ip, no user agent, no referrer,
// because a log line is stored content too. if this ever sits
// behind a proxy, the proxy must overwrite (not append) the
// forwarded-for header and trustProxy must be set deliberately;
// default is to trust nothing but the socket.
import { createServer } from "node:http";
import { loadWall, saveWall, storeMtimeMs } from "./store.mjs";

const MAX_BODY = 2048;

export function createWallHandler({
  storePath, salt, now = () => Date.now(),
  origin = "https://tacitus.casuconsulto.click",
  trustProxy = false, log = () => {},
} = {}) {
  let wall = loadWall(storePath, { now, salt });
  let mtime = storeMtimeMs(storePath);

  const reloadIfChanged = () => {
    const m = storeMtimeMs(storePath);
    if (m !== mtime) {
      wall = loadWall(storePath, { now, salt });
      mtime = m;
    }
  };
  const persist = () => {
    saveWall(storePath, wall);
    mtime = storeMtimeMs(storePath);
  };

  const send = (res, status, body) => {
    const text = JSON.stringify(body);
    res.writeHead(status, {
      "content-type": "application/json",
      "cache-control": "no-store",
      "access-control-allow-origin": origin,
      "x-content-type-options": "nosniff",
    });
    res.end(text);
    return status;
  };

  return async (req, res) => {
    let status = 500;
    try {
      reloadIfChanged();
      // standalone main.mjs serves /wall/*; the lazy tenant host
      // strips the /wall tenant segment before the handler runs,
      // so both shapes name the same two routes and nothing else.
      const rawPath = new URL(req.url, "http://wall").pathname;
      const path = rawPath.startsWith("/wall/")
        ? rawPath.slice(5) : rawPath;
      if (req.method === "GET" && path === "/state") {
        status = send(res, 200, {
          form: wall.formState(),
          lines: wall.approvedLines(),
        });
      } else if (req.method === "POST" && path === "/submit") {
        // two transports, one cap: standalone streams the body;
        // the lazy host hands over a pre-parsed req.body (object
        // for json, Buffer otherwise) and no socket at all.
        let body = null, size = 0, badJson = false;
        if (req.body !== undefined) {
          if (Buffer.isBuffer(req.body) || typeof req.body === "string") {
            size = Buffer.byteLength(req.body);
            try { body = JSON.parse(req.body.toString()); }
            catch { badJson = true; }
          } else {
            body = req.body;
            size = Buffer.byteLength(JSON.stringify(body ?? null));
          }
        } else {
          const chunks = [];
          for await (const c of req) {
            size += c.length;
            if (size <= MAX_BODY) chunks.push(c);
          }
          if (size <= MAX_BODY) {
            try { body = JSON.parse(Buffer.concat(chunks).toString()); }
            catch { badJson = true; }
          }
        }
        if (size > MAX_BODY) {
          status = send(res, 413, { ok: false, error: "too-big" });
        } else if (badJson || body === null || typeof body !== "object") {
          status = send(res, 400, { ok: false, error: "bad-json" });
        } else {
          // trustProxy takes the LAST forwarded-for entry: the
          // entry the nearest proxy appended is its peer; earlier
          // entries are whatever the client claimed. taking the
          // first (slice 5) let a submitter mint a fresh identity
          // per request by spoofing the header.
          const forwarded = String(req.headers["x-forwarded-for"] ?? "")
            .split(",").map((x) => x.trim()).filter(Boolean);
          const submitterKey = trustProxy
            ? forwarded[forwarded.length - 1] || req.socket?.remoteAddress
            : req.socket?.remoteAddress;
          if (!submitterKey) {
            // no socket and no trusted forwarded key: every
            // stranger would hash to the same identity, so refuse
            // rather than enforce one-line-per-everyone.
            status = send(res, 503, { ok: false, error: "wall-unavailable" });
          } else {
            const r = wall.submit({
              line: body.line, honeypot: body.honeypot ?? "",
              fillMs: body.fillMs ?? 0, submitterKey,
            });
            if (r.ok) persist();
            status = send(res, r.ok ? 201 : 403, r);
          }
        }
      } else if (req.method === "OPTIONS" &&
          (path === "/state" || path === "/submit")) {
        res.writeHead(204, {
          "access-control-allow-origin": origin,
          "access-control-allow-methods": "GET, POST",
          "access-control-allow-headers": "content-type",
        });
        res.end();
        status = 204;
      } else {
        status = send(res, 404, { ok: false, error: "no-such-route" });
      }
    } catch {
      // store failed audit on reload, or worse: fail closed.
      status = send(res, 503, { ok: false, error: "wall-unavailable" });
    }
    log(`${req.method} ${new URL(req.url, "http://wall").pathname} ${status}`);
  };
}

export function createWallServer(opts = {}) {
  return createServer(createWallHandler(opts));
}
