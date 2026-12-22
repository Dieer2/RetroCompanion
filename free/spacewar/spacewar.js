/* The page of Spacewar!: the tube, the keys and the score. MIT, part of Retro Companion. */
"use strict";
(async () => {
  const $ = id => document.getElementById(id), N = 1024;
  const tape = new Uint8Array(await (await fetch("spacewar.rim")).arrayBuffer());
  const SCORE = [0o3255, 0o3256];                       // "1sc" and "2sc" in the program's listing
  const SWITCH = ["The ships keep turning, as things do in space", "The star pulls less", "One torpedo at a time", "No stars in the background", "The star kills", "No star in the middle"];

  // ---- the tube: a blue-white flash and a yellow-green afterglow (phosphor P7)
  const ctx = $("tube").getContext("2d", {alpha: false}), img = ctx.createImageData(N, N), px = new Uint32Array(img.data.buffer);
  const flash = new Float32Array(N * N), glow = new Float32Array(N * N), lit = new Uint8Array(N * N);
  let list = [];
  px.fill(0xff000000);
  const spot = (x, y, a) => { if (x < 0 || y < 0 || x >= N || y >= N) return; const i = y * N + x; if (!lit[i]) { lit[i] = 1; list.push(i); } flash[i] = Math.min(1.6, flash[i] + a); glow[i] = Math.min(1, glow[i] + a * .55); };
  const bright = [.62, .3, .42, .52, .62, .75, .9, 1];
  function point(x, y, b) {
    const a = bright[b & 7]; x += 512; y = 511 - y;
    spot(x, y, a); spot(x + 1, y, a * .5); spot(x - 1, y, a * .5); spot(x, y + 1, a * .5); spot(x, y - 1, a * .5);
  }
  function draw(dt) {
    const f = Math.exp(-dt / 28), g = Math.exp(-dt / 420), stay = [];
    for (const i of list) {
      const a = flash[i], b = glow[i];
      const red = Math.min(255, a * 190 + b * 120), green = Math.min(255, a * 215 + b * 190), blue = Math.min(255, a * 255 + b * 60);
      px[i] = 0xff000000 | blue << 16 | green << 8 | red;
      flash[i] = a * f; glow[i] = b * g;
      if (glow[i] > .02) stay.push(i); else { flash[i] = glow[i] = lit[i] = 0; px[i] = 0xff000000; }
    }
    list = stay;
    ctx.putImageData(img, 0, 0);
  }

  // ---- the control boxes: 4 bits for each ship, left, right, rocket, torpedo; both turns at once are hyperspace
  const down = new Set();
  const BOX = {KeyA: 0o400000, KeyD: 0o200000, KeyW: 0o100000, KeyS: 0o40000, KeyQ: 0o600000, ArrowLeft: 0o10, ArrowRight: 0o4, ArrowUp: 0o2, ArrowDown: 0o1, ShiftRight: 0o14, ControlRight: 0o14};
  addEventListener("keydown", e => { if (e.code in BOX && !e.ctrlKey | e.code === "ControlRight") { down.add(e.code); e.preventDefault(); } else if (e.code === "KeyP") $("stop").click(); });
  addEventListener("keyup", e => down.delete(e.code));
  addEventListener("blur", () => down.clear());

  let sense = +(localStorage.getItem("sense") || 0), pdp, seen = "", last = 0, held = false, rounds = [0, 0], jumped = 0;
  $("switches").innerHTML = SWITCH.map((t, i) => `<label><input type="checkbox" data-n="${i}" ${sense & 32 >> i ? "checked" : ""}><span>${i + 1}: ${t}</span></label>`).join("");
  $("switches").onchange = e => { const b = 32 >> +e.target.dataset.n; sense = e.target.checked ? sense | b : sense & ~b; pdp.sense = sense; localStorage.setItem("sense", sense); e.target.blur(); };
  function start() { pdp = new PDP1(tape, point); pdp.sense = sense; rounds = [0, 0]; seen = ""; last = 0; }
  function score() {
    const now = SCORE.map(a => pdp.m[a]), s = now.join();
    if (s === seen) return;
    const won = now.findIndex((n, i) => n > rounds[i]);
    rounds = now; seen = s;
    const text = `Wedge ${now[0]}, Needle ${now[1]}`;
    $("score").textContent = text;
    Companion.display({location: "In orbit", stats: text}, text);
    if (won >= 0) { Companion.unlock("round"); if (Math.max(...now) >= 5) Companion.unlock("five"); if (Math.abs(now[0] - now[1]) >= 3) Companion.unlock("ahead"); }
  }
  function frame(t) {
    requestAnimationFrame(frame);
    const dt = last ? Math.min(50, t - last) : 16;
    last = t;
    if (held) return;
    let c = 0;
    for (const k of down) c |= BOX[k];
    pdp.control = c;
    if ((c & 0o600000) === 0o600000 || (c & 0o14) === 0o14) { if (++jumped === 8) Companion.unlock("jump"); } else jumped = 0;
    pdp.run(pdp.time + dt * 1000);
    draw(dt);
    score();
  }
  $("again").onclick = e => { start(); e.target.blur(); };
  $("stop").onclick = e => { held = !held; $("stop").textContent = held ? "Go on" : "Pause"; $("stop").setAttribute("aria-pressed", held); Companion.paused(held); e.target.blur(); };
  const help = on => { $("help").hidden = !on; $("keys").setAttribute("aria-pressed", on); };
  $("keys").onclick = e => { help($("help").hidden); localStorage.setItem("read", 1); e.target.blur(); };
  help(!localStorage.getItem("read"));
  start();
  requestAnimationFrame(frame);
})();
