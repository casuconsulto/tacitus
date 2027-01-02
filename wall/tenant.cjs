'use strict';
// lazy tenant entry for the shared wall — slice 6b (2027-01-02).
//
// the lazy node host cannot run main.mjs: tenants are
// module.exports = async (req, res) handlers, imported on first
// hit, env applied around import and around each call, calls
// serialized host-wide, the /wall segment stripped, body
// pre-parsed, and there is no socket. so this adapter is the
// deployable shape, and main.mjs stays the standalone shape.
//
// config is read inside the handler, never at import: the host
// partitions process.env per (tenant, env) around the call, and
// a value captured at import would be whichever env imported
// first. same fail-closed rules as main.mjs minus the port:
// real env salt, absolute store, trust-proxy exactly "1"/"0",
// https origin. a bad config answers 503 wall-unavailable and
// creates nothing — refused, not half-open.
//
// trust proxy defaults OFF here too, which behind the router
// means no submitter key and submits refused 503: deploying
// closed must not silently become deploying with spoofable
// identity. opening requires WALL_TRUST_PROXY=1 set deliberately
// in the tenant env file, after the forwarded-for chain on the
// box is verified to append (endpoint takes the last entry).
const path = require('path');
const crypto = require('crypto');
const { pathToFileURL } = require('url');

let handlerPromise = null;
const handlers = new Map(); // config fingerprint -> handler

function configFromEnv(env) {
  const salt = env.WALL_SALT ?? '';
  if (salt.length < 16 || salt === 'prototype-salt')
    throw new Error('WALL_SALT missing or too weak');
  const storePath = env.WALL_STORE ?? '';
  if (!path.isAbsolute(storePath))
    throw new Error('WALL_STORE must be absolute');
  const trust = env.WALL_TRUST_PROXY;
  if (trust !== undefined && trust !== '0' && trust !== '1')
    throw new Error('WALL_TRUST_PROXY must be exactly "1" or "0"');
  const origin = env.WALL_ORIGIN ?? 'https://tacitus.casuconsulto.click';
  if (!origin.startsWith('https://'))
    throw new Error('WALL_ORIGIN must be https');
  return { salt, storePath, trustProxy: trust === '1', origin };
}

module.exports = async (req, res) => {
  let cfg;
  try {
    cfg = configFromEnv(process.env);
  } catch {
    res.writeHead(503, { 'content-type': 'application/json',
      'cache-control': 'no-store' });
    return res.end(JSON.stringify({ ok: false, error: 'wall-unavailable' }));
  }
  if (!handlerPromise) {
    handlerPromise = import(
      pathToFileURL(path.join(__dirname, 'endpoint.mjs')).href);
  }
  const { createWallHandler } = await handlerPromise;
  // fingerprint, never the salt itself, as the cache key.
  const key = crypto.createHash('sha256')
    .update([cfg.storePath, cfg.salt, cfg.origin,
      String(cfg.trustProxy)].join('\0')).digest('hex');
  if (!handlers.has(key)) {
    handlers.set(key, createWallHandler({
      storePath: cfg.storePath, salt: cfg.salt,
      origin: cfg.origin, trustProxy: cfg.trustProxy,
      log: (l) => console.log(l),
    }));
  }
  return handlers.get(key)(req, res);
};
