/* A Z-machine, version 3: the virtual computer Infocom's first text adventures were written for.
   Written from the Z-Machine Standards Document 1.1 (inform-fiction.org). MIT, part of Retro Companion.
   run() goes on until the story wants a line ("input"), ends ("quit") and so on; send(line) answers it. */
"use strict";
const ZA = ["abcdefghijklmnopqrstuvwxyz", "ABCDEFGHIJKLMNOPQRSTUVWXYZ", " \n0123456789.,!?_#'\"/\\-:()"];

class ZMachine {
  constructor(bytes, io) {
    this.file = Uint8Array.from(bytes);
    if (this.file[0] !== 3) throw new Error("Only version 3 stories can be played here");
    this.io = io;                       // print(text), save(snapshot) -> bool, load() -> snapshot or null
    this.seed = 1;
    this.restart();
  }
  restart() {
    this.m = Uint8Array.from(this.file);
    this.m[1] = (this.m[1] & ~0x10) | 0x20;     // there is a status line; there is an upper window
    this.statics = this.w(0x0e); this.globals = this.w(0x0c); this.objects = this.w(0x0a);
    this.abbr = this.w(0x18); this.dict = this.w(0x08);
    this.pc = this.w(0x06);
    this.stack = []; this.frames = [{ret: 0, locals: [], base: 0, store: 0}];
    this.over = false; this.want = null; this.streams = {screen: true, mem: []}; this.upper = false;
    const n = this.m[this.dict];
    this.seps = [...this.m.slice(this.dict + 1, this.dict + 1 + n)].map(c => String.fromCharCode(c));
    this.entryLen = this.m[this.dict + 1 + n]; this.entries = this.w(this.dict + 2 + n); this.words = this.dict + 4 + n;
  }
  // memory
  w(a) { return this.m[a] << 8 | this.m[a + 1]; }
  setw(a, v) { this.setb(a, v >> 8); this.setb(a + 1, v); }
  setb(a, v) { if (a >= this.statics) throw new Error("The story wrote outside its own memory"); this.m[a] = v & 255; }
  static s(v) { return v << 16 >> 16; }
  get(v, peek) {
    if (v === 0) {
      if (this.stack.length <= this.frames[this.frames.length - 1].base) throw new Error("The story's stack is empty");
      return peek ? this.stack[this.stack.length - 1] : this.stack.pop();
    }
    return v < 16 ? this.frames[this.frames.length - 1].locals[v - 1] : this.w(this.globals + 2 * (v - 16));
  }
  set(v, x, poke) {
    x &= 0xffff;
    if (v === 0) { if (poke) this.stack[this.stack.length - 1] = x; else this.stack.push(x); }
    else if (v < 16) this.frames[this.frames.length - 1].locals[v - 1] = x;
    else this.setw(this.globals + 2 * (v - 16), x);
  }
  store(x) { this.set(this.m[this.pc++], x); }
  branch(ok) {
    const b = this.m[this.pc++];
    let off = b & 63;
    if (!(b & 64)) { off = off << 8 | this.m[this.pc++]; if (off & 0x2000) off -= 0x4000; }
    if (!!ok !== !!(b & 128)) return;
    if (off === 0 || off === 1) this.ret(off); else this.pc += off - 2;
  }
  call(a) {
    const store = this.m[this.pc++];
    if (!a[0]) return this.set(store, 0);
    let at = a[0] * 2;
    const locals = [];
    for (let n = this.m[at++], i = 0; i < n; i++, at += 2) locals.push(i + 1 < a.length ? a[i + 1] : this.w(at));
    this.frames.push({ret: this.pc, locals, base: this.stack.length, store});
    this.pc = at;
  }
  ret(x) {
    const f = this.frames.pop();
    this.stack.length = f.base; this.pc = f.ret;
    this.set(f.store, x);
  }
  // text
  print(s) {
    const t = this.streams.mem[this.streams.mem.length - 1];
    if (t) for (const c of s) { this.setb(t.at + 2 + t.n, c === "\n" ? 13 : c.charCodeAt(0)); t.n++; }
    else if (this.streams.screen && !this.upper) this.io.print(s);
  }
  static chr(c) { return c === 13 ? "\n" : c >= 32 && c < 127 ? String.fromCharCode(c) : c ? "?" : ""; }
  text(a, inside) {                     // -> [text, the address after it]
    let out = "", alpha = 0, abbr = 0, ten = null, word;
    do {
      word = this.w(a); a += 2;
      for (const c of [word >> 10 & 31, word >> 5 & 31, word & 31]) {
        if (ten) { ten.push(c); if (ten.length === 2) { out += ZMachine.chr(ten[0] << 5 | ten[1]); ten = null; } }
        else if (abbr) { out += inside ? "" : this.text(this.w(this.abbr + 2 * (32 * (abbr - 1) + c)) * 2, true)[0]; abbr = 0; }
        else if (c === 0) { out += " "; alpha = 0; }
        else if (c < 4) { abbr = c; alpha = 0; }
        else if (c < 6) alpha = c - 3;
        else { if (alpha === 2 && c === 6) ten = []; else out += ZA[alpha][c - 6]; alpha = 0; }
      }
    } while (!(word & 0x8000));
    return [out, a];
  }
  encode(word) {                        // a word as the dictionary keeps it: six characters in two words
    const z = [];
    for (const c of word.slice(0, 6)) {
      let i = ZA[0].indexOf(c);
      if (i >= 0) z.push(i + 6);
      else if ((i = ZA[2].indexOf(c, 1)) > 0) z.push(5, i + 6);
      else z.push(5, 6, c.charCodeAt(0) >> 5 & 31, c.charCodeAt(0) & 31);
    }
    while (z.length < 6) z.push(5);
    return [z[0] << 10 | z[1] << 5 | z[2], z[3] << 10 | z[4] << 5 | z[5] | 0x8000];
  }
  look(word) {
    const [a, b] = this.encode(word);
    for (let i = 0, at = this.words; i < this.entries; i++, at += this.entryLen) if (this.w(at) === a && this.w(at + 2) === b) return at;
    return 0;
  }
  tokens(line, parse) {
    const found = [];
    let i = 0;
    while (i < line.length) {
      if (line[i] === " ") { i++; continue; }
      let j = i + 1;
      if (!this.seps.includes(line[i])) while (j < line.length && line[j] !== " " && !this.seps.includes(line[j])) j++;
      found.push([line.slice(i, j), i]); i = j;
    }
    const n = Math.min(found.length, this.m[parse]);
    this.setb(parse + 1, n);
    for (let k = 0; k < n; k++) {
      const at = parse + 2 + 4 * k;
      this.setw(at, this.look(found[k][0])); this.setb(at + 2, found[k][0].length); this.setb(at + 3, found[k][1] + 1);
    }
  }
  // objects: 31 default properties, then 9 bytes each (4 attributes, parent, sibling, child, property table)
  obj(n) { return this.objects + 62 + 9 * (n - 1); }
  parent(n) { return n ? this.m[this.obj(n) + 4] : 0; }
  sibling(n) { return n ? this.m[this.obj(n) + 5] : 0; }
  child(n) { return n ? this.m[this.obj(n) + 6] : 0; }
  name(n) { const p = n ? this.w(this.obj(n) + 7) : 0; return p && this.m[p] ? this.text(p + 1)[0] : ""; }
  unlink(n) {
    const p = this.parent(n);
    if (!p) return;
    if (this.child(p) === n) this.setb(this.obj(p) + 6, this.sibling(n));
    else { let c = this.child(p); while (c && this.sibling(c) !== n) c = this.sibling(c); if (c) this.setb(this.obj(c) + 5, this.sibling(n)); }
    this.setb(this.obj(n) + 4, 0); this.setb(this.obj(n) + 5, 0);
  }
  props(n) { const p = this.w(this.obj(n) + 7); return p + 1 + 2 * this.m[p]; }
  prop(n, id) {                         // the address of its data, or 0
    if (!n) return 0;
    for (let at = this.props(n); this.m[at]; at += 2 + (this.m[at] >> 5)) if ((this.m[at] & 31) === id) return at + 1;
    return 0;
  }
  rnd(n) {                              // xorshift, so that a saved game goes on the same way
    let x = this.seed; x ^= x << 13; x ^= x >>> 17; x ^= x << 5; this.seed = x >>> 0 || 1;
    return this.seed % n + 1;
  }
  // saved games
  snapshot(at) {
    return {at, pc: this.pc, seed: this.seed, stack: [...this.stack], frames: this.frames.map(f => ({...f, locals: [...f.locals]})),
      want: this.want && {...this.want}, mem: this.m.slice(0, this.statics)};
  }
  resume(s) {
    this.restart();
    this.m.set(s.mem); this.pc = s.pc; this.seed = s.seed; this.stack = [...s.stack];
    this.frames = s.frames.map(f => ({...f, locals: [...f.locals]})); this.want = s.want && {...s.want};
  }
  get status() {
    const time = !!(this.m[1] & 2);
    return {place: this.name(this.get(16)), score: time ? null : ZMachine.s(this.get(17)), moves: time ? null : this.get(18)};
  }

  send(line) {
    const {text, parse} = this.want;
    this.want = null;
    line = line.toLowerCase().replace(/[^\x20-\x7e]/g, "").slice(0, this.m[text] - 1);
    for (let i = 0; i < line.length; i++) this.setb(text + 1 + i, line.charCodeAt(i));
    this.setb(text + 1 + line.length, 0);
    this.tokens(line, parse);
    return this.run();
  }
  run() {
    if (this.want) return "input";
    for (let n = 0; !this.over; n++) {
      if (n > 5e7) throw new Error("The story does not stop");
      const r = this.step();
      if (r) return r;
    }
    return "quit";
  }
  step() {
    const op = this.m[this.pc++], a = [], S = ZMachine.s;
    const arg = t => { if (t === 0) { a.push(this.w(this.pc)); this.pc += 2; } else if (t === 1) a.push(this.m[this.pc++]); else if (t === 2) a.push(this.get(this.m[this.pc++])); };
    if (op >= 0xc0) {
      const types = this.m[this.pc++];
      for (let i = 6; i >= 0; i -= 2) { const t = types >> i & 3; if (t === 3) break; arg(t); }
      return op >= 0xe0 ? this.many(op & 31, a) : this.two(op & 31, a);
    }
    if (op >= 0x80) {
      const t = op >> 4 & 3;
      if (t === 3) return this.none(op & 15);
      arg(t);
      return this.one(op & 15, a[0]);
    }
    arg(op & 64 ? 2 : 1); arg(op & 32 ? 2 : 1);
    return this.two(op & 31, a);
  }
  two(op, a) {
    const S = ZMachine.s, [x, y] = a;
    switch (op) {
      case 1: return this.branch(a.slice(1).includes(x));
      case 2: return this.branch(S(x) < S(y));
      case 3: return this.branch(S(x) > S(y));
      case 4: { const v = S(this.get(x, true)) - 1; this.set(x, v, true); return this.branch(S(v) < S(y)); }
      case 5: { const v = S(this.get(x, true)) + 1; this.set(x, v, true); return this.branch(S(v) > S(y)); }
      case 6: return this.branch(this.parent(x) === y);
      case 7: return this.branch((x & y) === y);
      case 8: return this.store(x | y);
      case 9: return this.store(x & y);
      case 10: return this.branch(x && this.m[this.obj(x) + (y >> 3)] & 128 >> (y & 7));
      case 11: if (x) { const p = this.obj(x) + (y >> 3); this.setb(p, this.m[p] | 128 >> (y & 7)); } return;
      case 12: if (x) { const p = this.obj(x) + (y >> 3); this.setb(p, this.m[p] & ~(128 >> (y & 7))); } return;
      case 13: return this.set(x, y, true);
      case 14: if (!x || !y) return; this.unlink(x); this.setb(this.obj(x) + 4, y); this.setb(this.obj(x) + 5, this.child(y)); this.setb(this.obj(y) + 6, x); return;
      case 15: return this.store(this.w(x + 2 * y & 0xffff));
      case 16: return this.store(this.m[x + y & 0xffff]);
      case 17: { const p = this.prop(x, y); return this.store(!p ? this.w(this.objects + 2 * (y - 1)) : this.m[p - 1] >> 5 ? this.w(p) : this.m[p]); }
      case 18: return this.store(this.prop(x, y));
      case 19: { if (!x) return this.store(0); let p = this.props(x); if (y) { p = this.prop(x, y); p += 1 + (this.m[p - 1] >> 5); } return this.store(this.m[p] & 31); }
      case 20: return this.store(S(x) + S(y));
      case 21: return this.store(S(x) - S(y));
      case 22: return this.store(Math.imul(S(x), S(y)));
      case 23: if (!y) throw new Error("The story divided by zero"); return this.store(Math.trunc(S(x) / S(y)));
      case 24: if (!y) throw new Error("The story divided by zero"); return this.store(S(x) % S(y));
    }
    throw new Error("Unknown instruction 2OP:" + op);
  }
  one(op, x) {
    const S = ZMachine.s;
    switch (op) {
      case 0: return this.branch(x === 0);
      case 1: { const n = this.sibling(x); this.store(n); return this.branch(n); }
      case 2: { const n = this.child(x); this.store(n); return this.branch(n); }
      case 3: return this.store(this.parent(x));
      case 4: return this.store(x ? (this.m[x - 1] >> 5) + 1 : 0);
      case 5: return this.set(x, S(this.get(x, true)) + 1, true);
      case 6: return this.set(x, S(this.get(x, true)) - 1, true);
      case 7: return this.print(this.text(x)[0]);
      case 9: return x ? this.unlink(x) : undefined;
      case 10: return this.print(this.name(x));
      case 11: return this.ret(x);
      case 12: this.pc += S(x) - 2; return;
      case 13: return this.print(this.text(x * 2)[0]);
      case 14: return this.store(this.get(x, true));
      case 15: return this.store(~x);
    }
    throw new Error("Unknown instruction 1OP:" + op);
  }
  none(op) {
    switch (op) {
      case 0: return this.ret(1);
      case 1: return this.ret(0);
      case 2: case 3: { const [t, at] = this.text(this.pc); this.pc = at; this.print(t); if (op === 3) { this.print("\n"); this.ret(1); } return; }
      case 4: return;
      case 5: return this.branch(this.io.save(this.snapshot("save")));
      case 6: { const s = this.io.load(); if (!s) return this.branch(false); this.resume(s); return s.at === "save" ? this.branch(true) : "input"; }
      case 7: { const seed = this.seed; this.restart(); this.seed = seed; return; }
      case 8: return this.ret(this.get(0));
      case 9: this.get(0); return;
      case 10: this.over = true; return "quit";
      case 11: return this.print("\n");
      case 12: return;
      case 13: { let sum = 0; const end = Math.min(this.w(0x1a) * 2 || this.file.length, this.file.length); for (let i = 64; i < end; i++) sum += this.file[i]; return this.branch((sum & 0xffff) === this.w(0x1c)); }
    }
    throw new Error("Unknown instruction 0OP:" + op);
  }
  many(op, a) {
    const S = ZMachine.s;
    switch (op) {
      case 0: return this.call(a);
      case 1: return this.setw(a[0] + 2 * a[1] & 0xffff, a[2]);
      case 2: return this.setb(a[0] + a[1] & 0xffff, a[2]);
      case 3: { const p = this.prop(a[0], a[1]); if (!p) throw new Error("The story set a property that is not there"); return this.m[p - 1] >> 5 ? this.setw(p, a[2]) : this.setb(p, a[2]); }
      case 4: this.want = {text: a[0], parse: a[1]}; return "input";
      case 5: return this.print(ZMachine.chr(a[0]));
      case 6: return this.print(String(S(a[0])));
      case 7: { const n = S(a[0]); if (n > 0) return this.store(this.rnd(n)); this.seed = n ? -n : Date.now() >>> 0 || 1; return this.store(0); }
      case 8: this.stack.push(a[0]); return;
      case 9: { const v = this.get(0); return this.set(a[0], v, true); }
      case 10: return;
      case 11: this.upper = a[0] === 1; return;
      case 19: { const n = S(a[0]); if (n === 1) this.streams.screen = true; else if (n === -1) this.streams.screen = false;
        else if (n === 3) this.streams.mem.push({at: a[1], n: 0}); else if (n === -3) { const t = this.streams.mem.pop(); if (t) this.setw(t.at, t.n); } return; }
      case 20: case 21: return;
    }
    throw new Error("Unknown instruction VAR:" + op);
  }
}
if (typeof module !== "undefined") module.exports = {ZMachine};
