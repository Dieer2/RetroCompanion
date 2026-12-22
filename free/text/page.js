/* The page of a text adventure. What is played stands in story.json: {name, kind: "z" or "wasm", file, max, unit, ranks, about}.
   MIT, part of Retro Companion. */
"use strict";
(async () => {
  const $ = id => document.getElementById(id), out = $("out"), line = $("line"), box = $("box");
  const read = (k, d) => { try { const v = localStorage.getItem(k); return v ? JSON.parse(v) : d; } catch (e) { return d; } };
  const write = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); return true; } catch (e) { return false; } };
  const G = await (await fetch("story.json")).json();
  document.title = G.name;
  const bytes = new Uint8Array(await (await fetch(G.file)).arrayBuffer());
  const files = {                       // what the game itself saves
    all: read("files", {}), get(k) { return this.all[k]; },
    set(k, v) { this.all[k] = v; write("files", this.all); },
  };
  const story = G.kind === "z" ? new ZStory(bytes, files) : new WasmStory(bytes, files);
  let log = [], undo = [], typed = [], at = 0, over = false, busy = false, seen = "", slots = read("slots", []);

  // ---- the text
  function show(kind, text) {
    const p = document.createElement("p");
    if (kind) p.className = kind;
    p.textContent = text;
    out.append(p);
  }
  function put(kind, text) {
    if (!text) return;
    log.push([kind, text]);
    if (log.length > 400) log = log.slice(-300);
    show(kind, text);
  }
  const tidy = t => t.replace(/\r/g, "").replace(/\n*>\s*$/, "").replace(/^\n+|\s+$/g, "").replace(/\n{3,}/g, "\n\n");
  function redraw() { out.textContent = ""; for (const [k, t] of log) show(k, t); end(); }
  function end() { out.scrollTop = out.scrollHeight; }

  // ---- where the player stands
  function report() {
    const s = story.status, score = `${s.score} of ${G.max}`, moves = `${s.moves} ${s.moves === 1 ? "move" : "moves"}`;
    const place = s.place.replace(/^You're (in |at |on )?/, "").replace(/\.$/, "").replace(/^./, c => c.toUpperCase());
    $("place").textContent = place;
    $("score").textContent = `${G.unit || "Score"} ${score} · ${moves}`;
    const now = place + "/" + score + "/" + moves;
    if (now !== seen) {
      seen = now;
      const rank = [...G.ranks].reverse().find(r => s.score >= r.from);
      Companion.display({location: place, stats: `${G.unit || "Score"} ${score} · ${moves}`, ...(rank ? {about: [`Rank: ${rank.name}`]} : {})}, `${score}${G.unit ? " " + G.unit.toLowerCase() : " points"}, ${place}`);
    }
    for (const r of G.ranks) if (r.id && s.score >= r.from) Companion.unlock(r.id);
  }
  function keep() { write("now", {story: story.keep(), log: log.slice(-120), over}); }
  function state() {
    $("undo").disabled = !undo.length || busy;
    line.disabled = over;
    line.placeholder = over ? "The game is over. Undo, load a save or start a new game" : "";
  }
  async function take(r) {
    put("", tidy(r.text));
    over = r.over;
    report(); keep(); state(); end();
    if (story.saved) { story.saved = false; Companion.saved("Saved with the game's own command"); }
  }
  async function wrong(e) { console.error(e); put("note", "Something went wrong: " + e.message); end(); state(); }

  async function send(text) {
    if (busy || over) return;
    busy = true;
    const before = {story: story.keep(), n: log.length, over};
    put("you", "> " + text);
    try {
      const r = await story.send(text);
      undo.push({...before, log: log.slice(0, before.n)});
      if (undo.length > 60) undo.shift();
      busy = false;
      await take(r);
    } catch (e) { busy = false; await wrong(e); }
  }
  async function go(to, note) {           // to a place that was kept
    busy = true;
    try {
      await story.start(to.story);
      log = to.log.map(x => [...x]); over = !!to.over; seen = "";
      if (note) log.push(["note", note]);
      redraw(); report();
    } catch (e) { await wrong(e); }
    busy = false; keep(); state(); line.focus();
  }
  async function fresh() {
    log = []; undo = []; over = false; seen = ""; out.textContent = "";
    if (G.about) put("note", G.about);
    try { await take(await story.start()); } catch (e) { await wrong(e); }
    line.focus();
  }

  // ---- saves
  const esc = s => String(s).replace(/[&<>"]/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"})[c]);
  function drawSaves() {
    box.innerHTML = `<h2>Saves</h2><p>The game goes on by itself where you left it. A save is a place to come back to.</p>
      <div class="row"><button data-new="1">Save here</button></div>` + slots.map((s, i) => `<div class="row"><span>${esc(s.place)}<small>${esc(s.score)} · ${esc(s.when)}</small></span>
      <button data-load="${i}">Load</button><button data-drop="${i}">Delete</button></div>`).join("");
  }
  box.onclick = e => {
    const d = e.target.dataset;
    if (d.new) {
      const s = {story: story.keep(), log: log.slice(-60), over, place: $("place").textContent, score: $("score").textContent, when: new Date().toLocaleString("en-GB", {dateStyle: "medium", timeStyle: "short"})};
      if (write("slots", [s, ...slots])) { slots.unshift(s); Companion.saved(s.place); } else put("note", "There is no room for another save. Delete an old one first.");
      drawSaves(); line.focus();
    } else if (d.load) { box.hidden = true; undo = []; go(slots[+d.load], "Loaded"); }
    else if (d.drop) { slots.splice(+d.drop, 1); write("slots", slots); drawSaves(); }
  };
  $("saves").onclick = () => { box.hidden = !box.hidden; if (!box.hidden) drawSaves(); };
  let sure = 0;
  $("restart").onclick = () => {
    if (Date.now() - sure < 4000 || over) { $("restart").textContent = "New game"; sure = 0; return fresh(); }
    sure = Date.now(); $("restart").textContent = "Click again to start over";
    setTimeout(() => { $("restart").textContent = "New game"; }, 4000);
  };
  $("undo").onclick = () => { const u = undo.pop(); if (u && !busy) go(u); };

  // ---- letters and keys
  let size = read("size", 17);
  const sized = n => { size = Math.min(28, Math.max(13, n)); document.documentElement.style.setProperty("--size", size + "px"); write("size", size); end(); };
  $("less").onclick = () => sized(size - 1); $("more").onclick = () => sized(size + 1);
  sized(size);
  $("ask").onsubmit = e => {
    e.preventDefault();
    const t = line.value.trim();
    if (!t || busy) return;
    line.value = ""; typed.push(t); at = typed.length;
    send(t);
  };
  line.onkeydown = e => {
    if (e.key === "ArrowUp" && at > 0) { line.value = typed[--at]; e.preventDefault(); }
    else if (e.key === "ArrowDown" && at < typed.length) { line.value = typed[++at] || ""; e.preventDefault(); }
  };
  document.onkeydown = e => {
    if (e.key === "Escape") box.hidden = true;
    if (e.ctrlKey && e.key === "z" && !line.value) { e.preventDefault(); $("undo").click(); }
    else if (e.key.length === 1 && !e.ctrlKey && !e.altKey && document.activeElement.tagName !== "INPUT") line.focus();
  };
  const now = read("now", null);
  if (now && now.story) await go(now); else await fresh();
})();
