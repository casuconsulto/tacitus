// wall entrypoint — slice 6a (2027-01-02), fail-closed boot.
// slice 5 built the endpoint as a library and said the salt comes
// from the service environment; nothing enforced that, and the
// Wall default salt is a string printed in this repo. deploying
// that as-is would make every submitter hash guessable by anyone
// who can read. so the entrypoint refuses to start unless the
// environment actually supplies what the spec assumed:
//
//   WALL_SALT       required, >= 16 chars, never the prototype
//                   default. secret: environment only, never repo.
//   WALL_STORE      required, absolute path to the one json store.
//                   absent file still boots closed (store.mjs).
//   WALL_PORT       required, explicit. no invented default port
//                   to collide with a neighbor tenant.
//   WALL_HOST       optional, default 127.0.0.1 (behind the api
//                   host, never directly public by accident).
//   WALL_TRUST_PROXY optional, exactly "1" or "0"/unset. anything
//                   else is a typo, and a typo here decides whose
//                   address gets hashed — refuse, don't guess.
//   WALL_ORIGIN     optional, default the corner, https only.
//
// a refused boot is the safe failure: no listener, no store
// created, nothing half-open. deploying closed (slice 6) starts
// from a process that cannot start wrong.
import { isAbsolute } from "node:path";
import { pathToFileURL } from "node:url";
import { createWallServer } from "./endpoint.mjs";

export function configFromEnv(env = process.env) {
  const salt = env.WALL_SALT ?? "";
  if (salt.length < 16 || salt === "prototype-salt")
    throw new Error("WALL_SALT missing or too weak: refusing to boot");
  const storePath = env.WALL_STORE ?? "";
  if (!isAbsolute(storePath))
    throw new Error("WALL_STORE must be an absolute path: refusing to boot");
  const port = Number(env.WALL_PORT);
  if (!Number.isInteger(port) || port < 1 || port > 65535)
    throw new Error("WALL_PORT must be an explicit port 1-65535: refusing to boot");
  const trust = env.WALL_TRUST_PROXY;
  if (trust !== undefined && trust !== "0" && trust !== "1")
    throw new Error('WALL_TRUST_PROXY must be exactly "1" or "0": refusing to boot');
  const origin = env.WALL_ORIGIN ?? "https://tacitus.casuconsulto.click";
  if (!origin.startsWith("https://"))
    throw new Error("WALL_ORIGIN must be https: refusing to boot");
  return {
    salt, storePath, port,
    host: env.WALL_HOST ?? "127.0.0.1",
    trustProxy: trust === "1",
    origin,
  };
}

export function startWall(env = process.env, log = (l) => console.log(l)) {
  const cfg = configFromEnv(env);
  const server = createWallServer({
    storePath: cfg.storePath, salt: cfg.salt,
    origin: cfg.origin, trustProxy: cfg.trustProxy, log,
  });
  server.listen(cfg.port, cfg.host, () =>
    log(`wall listening ${cfg.host}:${cfg.port} (boots closed unless store says otherwise)`));
  return server;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  try {
    const server = startWall();
    for (const sig of ["SIGTERM", "SIGINT"])
      process.on(sig, () => server.close(() => process.exit(0)));
  } catch (e) {
    console.error(e.message);
    process.exit(1);
  }
}
