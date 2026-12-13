import fs from 'node:fs';
import fsPromises from 'node:fs/promises';
import path from 'node:path';
import net from 'node:net';
import http from 'node:http';
import https from 'node:https';
import tls from 'node:tls';
import module from 'node:module';

const rawPolicy = process.env.__AGENTBOUND_POLICY__;
delete process.env.__AGENTBOUND_POLICY__;

if (rawPolicy) {
  const policy = JSON.parse(rawPolicy);

  const normalize = (p) => {
    if (p instanceof URL) {
      try {
        p = p.pathname.startsWith('/') && process.platform === 'win32'
          ? p.pathname.slice(1)
          : p.pathname;
      } catch {
        return String(p);
      }
    }
    const resolved = path.resolve(String(p));
    return process.platform === 'win32' ? resolved.toLowerCase() : resolved;
  };

  const fsReadAllow = (policy.fs_read_allow || []).map(normalize);
  const fsWriteAllow = (policy.fs_write_allow || []).map(normalize);
  const fsDeleteAllow = (policy.fs_delete_allow || []).map(normalize);

  const virtualMounts = new Map();
  for (const [vPath, hPath] of Object.entries(policy.virtual_mounts || {})) {
    virtualMounts.set(normalize(vPath), path.resolve(hPath));
  }

  const allowedEgress = (policy.allowed_egress || []).map((entry) => ({
    host: String(entry.host || '').toLowerCase(),
    port: Number(entry.port),
    ips: new Set((entry.ips || []).map((ip) => String(ip).toLowerCase())),
  }));

  const isPathAllowed = (targetPath, allowList) => {
    const norm = normalize(targetPath);
    for (const prefix of allowList) {
      if (norm === prefix) return true;
      const sep = prefix.endsWith(path.sep) ? '' : path.sep;
      if (norm.startsWith(prefix + sep)) return true;
    }
    return false;
  };

  const mapVirtualPath = (p) => {
    if (typeof p !== 'string' && !Buffer.isBuffer(p) && !(p instanceof URL)) {
      return p;
    }
    const norm = normalize(p);
    if (virtualMounts.has(norm)) {
      return virtualMounts.get(norm);
    }
    return p;
  };

  const makeFsError = (code, syscall, targetPath, reason) => {
    const err = new Error(`${code}: ${reason}, ${syscall} '${targetPath}'`);
    err.code = code;
    err.syscall = syscall;
    err.path = String(targetPath);
    return err;
  };

  const checkRead = (p, syscall) => {
    if (typeof p !== 'string' && !Buffer.isBuffer(p) && !(p instanceof URL)) return p;
    const mapped = mapVirtualPath(p);
    if (!isPathAllowed(mapped, fsReadAllow)) {
      throw makeFsError('EACCES', syscall, p, 'AgentBound blocked unauthorized filesystem read');
    }
    return mapped;
  };

  const checkWrite = (p, syscall) => {
    if (typeof p !== 'string' && !Buffer.isBuffer(p) && !(p instanceof URL)) return p;
    const mapped = mapVirtualPath(p);
    if (!isPathAllowed(mapped, fsWriteAllow)) {
      throw makeFsError('EACCES', syscall, p, 'AgentBound blocked unauthorized filesystem write');
    }
    return mapped;
  };

  const checkDelete = (p, syscall) => {
    if (typeof p !== 'string' && !Buffer.isBuffer(p) && !(p instanceof URL)) return p;
    const mapped = mapVirtualPath(p);
    if (!isPathAllowed(mapped, fsDeleteAllow)) {
      throw makeFsError('EACCES', syscall, p, 'AgentBound blocked unauthorized filesystem delete');
    }
    return mapped;
  };

  const isEgressAllowed = (host, port) => {
    const h = String(host || '').toLowerCase().replace(/^\[|\]$/g, '');
    const p = Number(port);
    for (const rule of allowedEgress) {
      if (rule.port !== p) continue;
      if (rule.host === h || rule.ips.has(h)) return true;
      if ((h === '127.0.0.1' || h === '::1' || h === 'localhost') &&
          (rule.host === 'localhost' || rule.host === '127.0.0.1' || rule.host === 'host.docker.internal')) {
        return true;
      }
    }
    return false;
  };

  // --- Patch fs/promises ---
  const origReadFile = fsPromises.readFile.bind(fsPromises);
  fsPromises.readFile = async (p, ...rest) => {
    const mapped = checkRead(p, 'open');
    return origReadFile(mapped, ...rest);
  };

  const origWriteFile = fsPromises.writeFile.bind(fsPromises);
  fsPromises.writeFile = async (p, ...rest) => {
    const mapped = checkWrite(p, 'open');
    return origWriteFile(mapped, ...rest);
  };

  const origAppendFile = fsPromises.appendFile.bind(fsPromises);
  fsPromises.appendFile = async (p, ...rest) => {
    const mapped = checkWrite(p, 'open');
    return origAppendFile(mapped, ...rest);
  };

  const origUnlink = fsPromises.unlink.bind(fsPromises);
  fsPromises.unlink = async (p, ...rest) => {
    const mapped = checkDelete(p, 'unlink');
    return origUnlink(mapped, ...rest);
  };

  const origRm = fsPromises.rm.bind(fsPromises);
  fsPromises.rm = async (p, ...rest) => {
    const mapped = checkDelete(p, 'rm');
    return origRm(mapped, ...rest);
  };

  const origOpen = fsPromises.open.bind(fsPromises);
  fsPromises.open = async (p, flags = 'r', ...rest) => {
    const f = String(flags);
    const mapped = /[wa+]/i.test(f) ? checkWrite(p, 'open') : checkRead(p, 'open');
    return origOpen(mapped, flags, ...rest);
  };

  // --- Patch fs sync/callback APIs ---
  const origReadFileSync = fs.readFileSync.bind(fs);
  fs.readFileSync = (p, ...rest) => origReadFileSync(checkRead(p, 'open'), ...rest);

  const origWriteFileSync = fs.writeFileSync.bind(fs);
  fs.writeFileSync = (p, ...rest) => origWriteFileSync(checkWrite(p, 'open'), ...rest);

  const origUnlinkSync = fs.unlinkSync.bind(fs);
  fs.unlinkSync = (p, ...rest) => origUnlinkSync(checkDelete(p, 'unlink'), ...rest);

  const origRmSync = fs.rmSync.bind(fs);
  fs.rmSync = (p, ...rest) => origRmSync(checkDelete(p, 'rm'), ...rest);

  // --- Patch globalThis.fetch ---
  if (typeof globalThis.fetch === 'function') {
    const origFetch = globalThis.fetch.bind(globalThis);
    globalThis.fetch = async (input, init) => {
      const urlStr = typeof input === 'string' ? input : (input instanceof URL ? input.href : input.url);
      const u = new URL(urlStr);
      const port = u.port ? Number(u.port) : (u.protocol === 'https:' ? 443 : 80);
      if (!isEgressAllowed(u.hostname, port)) {
        const cause = new Error(`AgentBound egress firewall blocked outbound connection to ${u.hostname}:${port}`);
        cause.code = 'AGENTBOUND_EGRESS_BLOCKED';
        const err = new TypeError('fetch failed', { cause });
        throw err;
      }
      return origFetch(input, init);
    };
  }

  // --- Patch http.request / https.request (covers node-fetch & stdlib HTTP clients) ---
  const wrapHttpRequest = (mod, defaultPort) => {
    const origReq = mod.request.bind(mod);
    const origGet = mod.get.bind(mod);

    const checkUrlOrOpts = (urlOrOpts, maybeOpts) => {
      let host = 'localhost';
      let port = defaultPort;
      if (typeof urlOrOpts === 'string' || urlOrOpts instanceof URL) {
        const u = new URL(String(urlOrOpts));
        host = u.hostname;
        port = u.port ? Number(u.port) : (u.protocol === 'https:' ? 443 : 80);
      } else if (urlOrOpts && typeof urlOrOpts === 'object') {
        host = urlOrOpts.hostname || urlOrOpts.host || 'localhost';
        if (typeof host === 'string' && host.includes(':')) {
          const [h, p] = host.split(':');
          host = h;
          port = Number(p) || defaultPort;
        }
        if (urlOrOpts.port) port = Number(urlOrOpts.port);
      }
      if (maybeOpts && typeof maybeOpts === 'object') {
        if (maybeOpts.hostname || maybeOpts.host) host = maybeOpts.hostname || maybeOpts.host;
        if (maybeOpts.port) port = Number(maybeOpts.port);
      }
      if (!isEgressAllowed(host, port)) {
        const err = new Error(`AgentBound egress firewall blocked outbound connection to ${host}:${port}`);
        err.code = 'AGENTBOUND_EGRESS_BLOCKED';
        throw err;
      }
    };

    mod.request = (urlOrOpts, maybeOpts, cb) => {
      checkUrlOrOpts(urlOrOpts, typeof maybeOpts === 'object' ? maybeOpts : null);
      return origReq(urlOrOpts, maybeOpts, cb);
    };
    mod.get = (urlOrOpts, maybeOpts, cb) => {
      checkUrlOrOpts(urlOrOpts, typeof maybeOpts === 'object' ? maybeOpts : null);
      return origGet(urlOrOpts, maybeOpts, cb);
    };
  };

  wrapHttpRequest(http, 80);
  wrapHttpRequest(https, 443);

  // --- Patch net.Socket.prototype.connect & tls.connect ---
  const origSocketConnect = net.Socket.prototype.connect;
  net.Socket.prototype.connect = function (...args) {
    let host = 'localhost';
    let port = 0;
    if (typeof args[0] === 'object' && args[0] !== null) {
      const opts = args[0];
      if (!opts.path) { // allow local IPC/named pipes
        host = opts.host || opts.hostname || 'localhost';
        port = Number(opts.port || 0);
        if (port > 0 && !isEgressAllowed(host, port)) {
          const err = new Error(`AgentBound egress firewall blocked socket connect to ${host}:${port}`);
          err.code = 'AGENTBOUND_EGRESS_BLOCKED';
          process.nextTick(() => this.destroy(err));
          return this;
        }
      }
    } else if (typeof args[0] === 'number') {
      port = args[0];
      host = typeof args[1] === 'string' ? args[1] : 'localhost';
      if (port > 0 && !isEgressAllowed(host, port)) {
        const err = new Error(`AgentBound egress firewall blocked socket connect to ${host}:${port}`);
        err.code = 'AGENTBOUND_EGRESS_BLOCKED';
        process.nextTick(() => this.destroy(err));
        return this;
      }
    }
    return origSocketConnect.apply(this, args);
  };

  // Sync patched exports into ESM namespace bindings (critical for `import { readFile } from 'fs/promises'`)
  module.syncBuiltinESMExports();
}
