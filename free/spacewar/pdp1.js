/* A PDP-1 of 1959 with its Type 30 display, as far as Spacewar! needs it. Written from DEC's PDP-1 Handbook (F-15). MIT, part of
   Retro Companion. Words have 18 bits in ones' complement; a memory cycle takes 5 microseconds, a point on the display 50. */
"use strict";
const D = 0o777777, SIGN = 0o400000;

class PDP1 {
  constructor(tape, point) {
    this.m = new Int32Array(4096);
    this.point = point;                 // (x, y, brightness), x and y from -511 to 511
    this.ac = this.io = this.ov = this.flags = 0;
    this.test = 0; this.sense = 0;      // the test word and the six sense switches (the first is the highest bit)
    this.control = 0;                   // the control boxes, as "iot 11" reads them
    this.time = this.shown = 0;         // microseconds; when the display is ready again
    this.halted = false;
    this.pc = this.load(tape);
  }
  load(tape) {                          // paper tape in read-in mode: "dio address, word" again and again, then "jmp start"
    const words = [];
    let w = 0, n = 0;
    for (const c of tape) if (c & 0o200) { w = w << 6 | c & 0o77; if (++n === 3) { words.push(w); w = n = 0; } }
    for (let i = 0; i < words.length; i++) {
      if (words[i] >> 13 === 0o32 >> 1) this.m[words[i] & 0o7777] = words[++i];
      else if (words[i] >> 13 === 0o60 >> 1) return words[i] & 0o7777;
      else throw new Error("This is not a read-in tape");
    }
    throw new Error("The tape has no start");
  }
  run(until) { while (this.time < until && !this.halted) this.step(); if (this.halted) this.time = until; }
  add(a, b) {
    let r = a + b;
    if (r > D) r = r + 1 & D;
    if (~(a ^ b) & (a ^ r) & SIGN) this.ov = 1;
    return r;
  }
  step() {
    const at = this.pc;
    this.pc = at + 1 & 0o7777;
    this.exec(this.m[at]);
  }
  exec(w) {
    const op = w >> 13, m = this.m;
    let y = w & 0o7777;
    this.time += 5;
    if (op < 0o32 && op !== 0o7) for (let i = w >> 12 & 1; i; ) { const v = m[y]; y = v & 0o7777; i = v >> 12 & 1; this.time += 5; }
    if (op < 0o30) this.time += 5;
    switch (op) {
      case 0o1: this.ac &= m[y]; return;                                            // and
      case 0o2: this.ac |= m[y]; return;                                            // ior
      case 0o3: this.ac ^= m[y]; return;                                            // xor
      case 0o4: return this.exec(m[y]);                                             // xct
      case 0o7: { const t = w & 0o10000 ? y : 0o100; m[t] = this.ac; this.ac = this.ov << 17 | this.pc; this.pc = t + 1 & 0o7777; return; }    // jda, cal
      case 0o10: this.ac = m[y]; return;                                            // lac
      case 0o11: this.io = m[y]; return;                                            // lio
      case 0o12: m[y] = this.ac; return;                                            // dac
      case 0o13: m[y] = m[y] & 0o770000 | this.ac & 0o7777; return;                 // dap
      case 0o14: m[y] = m[y] & 0o7777 | this.ac & 0o770000; return;                 // dip
      case 0o15: m[y] = this.io; return;                                            // dio
      case 0o16: m[y] = 0; return;                                                  // dzm
      case 0o20: this.ac = this.add(this.ac, m[y]); if (this.ac === D) this.ac = 0; return;             // add
      case 0o21: this.ac = this.add(this.ac ^ D, m[y]) ^ D; return;                 // sub
      case 0o22: case 0o23: {                                                       // idx, isp
        let v = m[y] + 1;
        if (v >= D) v = v + 1 & D;
        this.ac = m[y] = v;
        if (op === 0o23 && !(v & SIGN)) this.pc = this.pc + 1 & 0o7777;
        return;
      }
      case 0o24: if (this.ac !== m[y]) this.pc = this.pc + 1 & 0o7777; return;      // sad
      case 0o25: if (this.ac === m[y]) this.pc = this.pc + 1 & 0o7777; return;      // sas
      case 0o26: {                                                                  // mus
        if (this.io & 1) { let r = this.ac + m[y]; if (r > D) r = r + 1 & D; this.ac = r === D ? 0 : r; }
        this.io = this.io >> 1 | (this.ac & 1) << 17; this.ac >>= 1; return;
      }
      case 0o27: {                                                                  // dis
        const t = this.ac >> 17;
        this.ac = (this.ac << 1 | this.io >> 17) & D; this.io = (this.io << 1 | t ^ 1) & D;
        let r = this.io & 1 ? this.ac + (m[y] ^ D) : this.ac + m[y] + 1;
        if (r > D) r = r + 1 & D;
        this.ac = r === D ? 0 : r; return;
      }
      case 0o30: this.pc = y; return;                                               // jmp
      case 0o31: this.ac = this.ov << 17 | this.pc; this.pc = y; return;            // jsp
      case 0o32: {                                                                  // the skips
        const s = y >> 3 & 7, f = y & 7;
        let ok = y & 0o100 && !this.ac || y & 0o200 && !(this.ac & SIGN) || y & 0o400 && this.ac & SIGN || y & 0o1000 && !this.ov || y & 0o2000 && !(this.io & SIGN)
          || s && !(s === 7 ? this.sense : this.sense & 64 >> s) || f && !(f === 7 ? this.flags : this.flags & 64 >> f);
        if (y & 0o1000) this.ov = 0;
        if (!!ok !== !!(w & 0o10000)) this.pc = this.pc + 1 & 0o7777;
        return;
      }
      case 0o33: {                                                                  // shift and rotate
        let {ac, io} = this;
        const how = w >> 9 & 0o17;
        for (let n = w & 0o777; n; n &= n - 1) {
          const a = ac >> 17, i = io >> 17, a0 = ac & 1, i0 = io & 1;
          switch (how) {
            case 0o1: ac = ac << 1 & D | a; break;
            case 0o2: io = io << 1 & D | i; break;
            case 0o3: ac = ac << 1 & D | i; io = io << 1 & D | a; break;
            case 0o5: ac = ac & SIGN | ac << 1 & 0o377777 | a; break;
            case 0o6: io = io & SIGN | io << 1 & 0o377777 | i; break;
            case 0o7: ac = ac & SIGN | ac << 1 & 0o377777 | i; io = io << 1 & D | a; break;
            case 0o11: ac = ac >> 1 | a0 << 17; break;
            case 0o12: io = io >> 1 | i0 << 17; break;
            case 0o13: ac = ac >> 1 | i0 << 17; io = io >> 1 | a0 << 17; break;
            case 0o15: ac = ac & SIGN | ac >> 1; break;
            case 0o16: io = io & SIGN | io >> 1; break;
            case 0o17: ac = ac & SIGN | ac >> 1; io = io >> 1 | a0 << 17; break;
          }
        }
        this.ac = ac; this.io = io; return;
      }
      case 0o34: this.ac = w & 0o10000 ? y ^ D : y; return;                         // law
      case 0o35: return this.iot(w, y);
      case 0o37: {                                                                  // the operate group
        if (y & 0o4000) this.io = 0;
        if (y & 0o200) this.ac = 0;
        if (y & 0o2000) this.ac |= this.test;
        if (y & 0o100) this.ac |= this.ov << 17 | this.pc;
        if (y & 0o1000) this.ac ^= D;
        const f = y & 7, bits = f === 7 ? 63 : f ? 64 >> f : 0;
        if (y & 0o10) this.flags |= bits; else this.flags &= ~bits;
        if (y & 0o400) this.halted = true;
        return;
      }
    }
    throw new Error("Unknown instruction " + w.toString(8));
  }
  iot(w, y) {
    const wait = w & 0o10000;
    if ((y & 0o77) === 0o7) {                                                       // dpy: a point
      if (this.time < this.shown) this.time = this.shown;
      const n = v => (v >>= 8, v & 0o1000 ? -(v ^ 0o1777) : v);
      this.point(n(this.ac), n(this.io), y >> 6 & 7);
      this.shown = this.time + 50;
      if (wait) this.time = this.shown;
    } else if ((y & 0o77) === 0o11) this.io = this.control;                         // the control boxes
    else if ((y & 0o77) === 0o4) this.io = 0;                                       // tyi
    else if (wait && this.time < this.shown) this.time = this.shown;                // ioh
  }
}
if (typeof module !== "undefined") module.exports = {PDP1};
