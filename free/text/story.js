/* The two kinds of story behind the page, with the same few calls. MIT, part of Retro Companion.
     start(kept)  -> {text, over}      a new game, or one that was kept
     send(line)   -> {text, over}
     keep()       what start() needs to go on from here
     status       {place, score, moves} */
"use strict";

const b64 = u => { let s = ""; for (let i = 0; i < u.length; i += 8192) s += String.fromCharCode(...u.subarray(i, i + 8192)); return btoa(s); };
const unb64 = s => Uint8Array.from(atob(s), c => c.charCodeAt(0));

class ZStory {                          // Zork: the Z-machine's own memory is kept
  constructor(bytes, files) {
    this.out = "";
    this.files = files;
    this.z = new ZMachine(bytes, {
      print: s => { this.out += s; },
      save: s => { files.set("game", this.pack(s)); this.saved = true; return true; },
      load: () => { const s = files.get("game"); return s ? this.unpack(s) : null; },
    });
    this.first = bytes;
  }
  // only what differs from the story file is written down
  pack(s) {
    const d = new Uint8Array(s.mem.length);
    for (let i = 0; i < d.length; i++) d[i] = s.mem[i] ^ this.first[i];
    const o = [];
    for (let i = 0; i < d.length; i++) { o.push(d[i]); if (!d[i]) { let n = 0; while (n < 255 && i + 1 < d.length && !d[i + 1]) { n++; i++; } o.push(n); } }
    return {...s, mem: b64(Uint8Array.from(o))};
  }
  unpack(s) {
    const p = unb64(s.mem), mem = this.first.slice(0, this.z.statics);
    for (let i = 0, k = 0; k < p.length; k++) { if (p[k]) mem[i++] ^= p[k]; else i += p[++k] + 1; }
    return {...s, mem};
  }
  async start(kept) {
    this.out = "";
    if (kept) { this.z.resume(this.unpack(kept)); return {text: "", over: false}; }
    this.z.restart();
    this.z.seed = Date.now() >>> 0 || 1;
    return this.done(this.z.run());
  }
  async send(line) { return this.done(this.z.send(line)); }
  done(r) { const text = this.out; this.out = ""; return {text, over: r === "quit"}; }
  keep() { return this.pack(this.z.snapshot("input")); }
  get status() { return this.z.status; }
}

/* Open Adventure: C code built for WebAssembly, which waits in the middle of its own loop for a line. It is kept as
   the lines typed so far: played again with the same random numbers they lead to the same place. */
class WasmStory {
  constructor(bytes, files) { this.bytes = bytes; this.files = files; this.lines = []; this.game = 0; }
  static get works() { return typeof WebAssembly.Suspending === "function" && typeof WebAssembly.promising === "function"; }

  async start(kept) {
    if (!WasmStory.works) throw new Error("This game needs a newer Microsoft Edge WebView2. Windows updates it by itself; restart the computer and try again.");
    this.module = this.module || await WebAssembly.compile(this.bytes);
    this.seed = kept ? kept.seed : Math.floor(Date.now() / 1000);
    this.lines = [];
    let r = await this.boot();
    for (const l of kept ? kept.lines : []) { if (r.over) break; r = await this.send(l); }
    return kept ? {text: "", over: r.over} : r;
  }
  boot() {
    const me = ++this.game, dec = new TextDecoder(), enc = new TextEncoder(), open = new Map();
    let m, out = [], next = 4;
    const view = () => new DataView(m.buffer), bytes = () => new Uint8Array(m.buffer);
    const files = this.files;
    const text = () => { let n = 0; for (const p of out) n += p.length; const u = new Uint8Array(n); n = 0; for (const p of out) { u.set(p, n); n += p.length; } out = []; return dec.decode(u); };
    const OK = 0, BADF = 8, NOENT = 44;
    const wasi = {
      args_sizes_get: (n, size) => { view().setUint32(n, 1, true); view().setUint32(size, 7, true); return OK; },
      args_get: (argv, buf) => { view().setUint32(argv, buf, true); bytes().set(enc.encode("advent\0"), buf); return OK; },
      clock_time_get: (id, precision, at) => { view().setBigUint64(at, BigInt(this.seed) * 1000000000n, true); return OK; },
      fd_fdstat_get: (fd, at) => {
        if (fd > 3 && !open.has(fd)) return BADF;
        bytes().fill(0, at, at + 24); view().setUint8(at, fd < 3 ? 2 : fd === 3 ? 3 : 4); for (const k of [8, 16]) view().setBigUint64(at + k, fd < 3 ? 0x1fffffdbn : 0x1fffffffn, true); return OK;     // a terminal cannot seek
      },
      fd_fdstat_set_flags: () => OK,
      fd_prestat_get: (fd, at) => { if (fd !== 3) return BADF; view().setUint32(at, 0, true); view().setUint32(at + 4, 1, true); return OK; },
      fd_prestat_dir_name: (fd, at) => { bytes()[at] = 46; return OK; },
      path_open: (dir, flags, path, len, oflags, rights, inherit, fdflags, at) => {
        const name = dec.decode(bytes().slice(path, path + len)).replace(/^\.\//, "").slice(0, 60);
        let data = files.get("file:" + name);
        if (data === undefined && !(oflags & 1)) return NOENT;
        data = data === undefined || oflags & 8 ? new Uint8Array(0) : unb64(data);
        open.set(next, {name, data, pos: 0, dirty: !!(oflags & 9)}); view().setUint32(at, next++, true); return OK;
      },
      fd_read: (fd, iovs, n, at) => {
        const f = open.get(fd);
        if (!f) return BADF;
        let sum = 0;
        for (let i = 0; i < n; i++) { const p = view().getUint32(iovs + 8 * i, true), l = view().getUint32(iovs + 8 * i + 4, true), d = f.data.subarray(f.pos, f.pos + l); bytes().set(d, p); f.pos += d.length; sum += d.length; }
        view().setUint32(at, sum, true); return OK;
      },
      fd_write: (fd, iovs, n, at) => {
        let sum = 0;
        const f = open.get(fd);
        for (let i = 0; i < n; i++) {
          const p = view().getUint32(iovs + 8 * i, true), l = view().getUint32(iovs + 8 * i + 4, true), d = bytes().slice(p, p + l);
          if (fd === 1 || fd === 2) out.push(d);
          else if (!f) return BADF;
          else { const u = new Uint8Array(Math.max(f.data.length, f.pos + l)); u.set(f.data); u.set(d, f.pos); f.data = u; f.pos += l; f.dirty = true; }
          sum += l;
        }
        view().setUint32(at, sum, true); return OK;
      },
      fd_seek: (fd, off, whence, at) => { const f = open.get(fd); if (!f) return fd < 3 ? 70 : BADF; f.pos = Number(off) + [0, f.pos, f.data.length][whence]; view().setBigUint64(at, BigInt(f.pos), true); return OK; },
      fd_close: fd => { const f = open.get(fd); if (!f) return BADF; if (f.dirty) { files.set("file:" + f.name, b64(f.data)); this.saved = true; } open.delete(fd); return OK; },
      proc_exit: code => { throw {exit: code}; },
    };
    const line = (buf, size) => new Promise(go => {
      this.answer({text: text(), over: false});
      this.type = s => { if (me !== this.game) return; const u = enc.encode(s).slice(0, size - 1); bytes().set(u, buf); bytes()[buf + u.length] = 0; go(u.length); };
    });
    const inst = new WebAssembly.Instance(this.module, {wasi_snapshot_preview1: wasi, rc: {line: new WebAssembly.Suspending(line)}});
    m = inst.exports.memory;
    this.x = inst.exports;
    const r = this.wait();
    WebAssembly.promising(inst.exports._start)().then(() => 0, e => { if (!e || e.exit === undefined) throw e; }).then(() => {
      if (me === this.game) this.answer({text: text(), over: true});
    }).catch(e => this.fail(e));
    return r;
  }
  wait() { return new Promise((yes, no) => { this.answer = yes; this.fail = no; }); }
  send(line) { this.lines.push(line); const r = this.wait(); this.type(line); return r; }
  keep() { return {seed: this.seed, lines: [...this.lines]}; }
  get status() {
    const u = new Uint8Array(this.x.memory.buffer), at = this.x.rc_place();
    return {place: new TextDecoder().decode(u.slice(at, u.indexOf(0, at))), score: this.x.rc_score(), moves: this.x.rc_turns()};
  }
}
if (typeof module !== "undefined") module.exports = {ZStory, WasmStory};
