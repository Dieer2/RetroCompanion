// The overlay window. Python sends the whole set of modules (OV.render); each module is redrawn
// only when its own data changed, so a list keeps its scroll position while the game runs.
"use strict";
const $ = (s, el) => (el || document).querySelector(s);
const api = () => window.pywebview.api;
const POPUP = location.search.includes("popup=1");
const REF = 380 - 2 * 12 - 2;     // the module width a plugin's map zoom is meant for
const DOCK_ORDER = [["guide", "tracker", "hero", "battle", "notes"], ["map", "ach", "log"]];

let M = null;
const drawn = {};                 // module name -> JSON it was drawn from
let tipRe = null, tipKey = "";
let lastH = 0;

// ---------------------------------------------------------------- the map
const bases = {};
function base(key) {
  if (!bases[key]) bases[key] = api().map_base(key).then(d => {
    const h = d.rows.length, w = h ? d.rows[0].length : 0;
    const c = document.createElement("canvas");
    c.width = w; c.height = h;
    c.sheet = tileSheet(d.tiles); c.art = d.art || d.rows;
    if (!w) return c;
    const g = c.getContext("2d"), img = g.createImageData(w, h), rgb = {};
    for (const [ch, col] of Object.entries(d.palette)) rgb[ch] = [1, 3, 5].map(i => parseInt(col.slice(i, i + 2), 16));
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
      const v = rgb[d.rows[y][x]] || [0, 0, 0], o = (y * w + x) * 4;
      img.data[o] = v[0]; img.data[o + 1] = v[1]; img.data[o + 2] = v[2]; img.data[o + 3] = 255;
    }
    g.putImageData(img, 0, 0);
    return c;
  });
  return bases[key];
}
function runs(path) {
  const out = [];
  for (const p of path) {
    const last = out.length && out[out.length - 1][out[out.length - 1].length - 1];
    if (last && Math.abs(p[0] - last[0]) + Math.abs(p[1] - last[1]) <= 2) out[out.length - 1].push(p);
    else out.push([p]);
  }
  return out.filter(r => r.length >= 2);
}
async function drawMap(cv, spec, avail, maxh) {
  let z = Math.max(1, Math.floor(spec.z * avail / REF));
  if (maxh) z = Math.max(1, Math.min(z, Math.floor(maxh / spec.vh)));
  const src = await base(spec.base);
  const {x0, y0, vw, vh} = spec;
  const mw = spec.wrap ? spec.mw : 1 << 30, mh = spec.wrap ? spec.mh : 1 << 30;
  cv.width = vw * z; cv.height = vh * z;
  const g = cv.getContext("2d");
  g.imageSmoothingEnabled = false;
  g.fillStyle = "#000"; g.fillRect(0, 0, cv.width, cv.height);
  const spans = (start, size, period) => {
    const out = [];
    for (let done = 0; done < size;) {
      const at = ((start + done) % period + period) % period, n = Math.min(size - done, period - at);
      out.push([at, n, done * z]); done += n;
    }
    return out;
  };
  const sheet = z >= ART_Z ? src.sheet : null;
  for (const [sy, nh, py] of spans(y0, vh, mh)) for (const [sx, nw, px] of spans(x0, vw, mw)) {
    if (sheet) sheet.area(g, src.art, sx, sy, Math.min(nw, src.width - sx), Math.min(nh, src.height - sy), px, py, z);
    else g.drawImage(src, sx, sy, nw, nh, px, py, nw * z, nh * z);
  }
  const mod = (a, n) => ((a % n) + n) % n;
  const vis = (x, y) => mod(x - x0, mw) < vw && mod(y - y0, mh) < vh;
  const pos = (x, y) => [mod(x - x0, mw) * z + z / 2, mod(y - y0, mh) * z + z / 2];
  for (const [x, y, c, ch] of spec.rects || []) if (vis(x, y)) { const [px, py] = pos(x, y); tileChange(g, sheet, ch, c, px - z / 2, py - z / 2, z); }
  if (z >= 9) {
    g.font = `${Math.max(6, z - 4)}px "Roboto Mono", Consolas, monospace`; g.textAlign = "center"; g.textBaseline = "middle"; g.fillStyle = sheet ? "#fff" : "#000";
    g.strokeStyle = "#12110f"; g.lineWidth = 3; g.lineJoin = "round";
    for (const [x, y, t] of spec.labels || []) if (vis(x, y)) {
      const [px, py] = pos(x, y);
      if (sheet) g.strokeText(t, px, py);
      g.fillText(t, px, py);
    }
  }
  const css = getComputedStyle(document.documentElement);
  const route = css.getPropertyValue("--route").trim() || "#7fd6e0", neg = css.getPropertyValue("--neg").trim() || "#ef5b5b";
  g.lineCap = g.lineJoin = "round";
  for (const pts of runs((spec.path || []).filter(p => vis(p[0], p[1])).map(([x, y]) => [mod(x - x0, mw) + x0, mod(y - y0, mh) + y0]))) {
    const w = Math.max(2, Math.floor(z / 4));
    g.beginPath(); pts.forEach(([x, y], i) => { const [px, py] = pos(x, y); i ? g.lineTo(px, py) : g.moveTo(px, py); });
    if (sheet) { g.strokeStyle = "#12110f"; g.lineWidth = w + 2; g.stroke(); }       // the squares are busier than plain colours
    g.strokeStyle = route; g.lineWidth = w; g.stroke();
  }
  if (spec.goal && vis(...spec.goal)) {
    const [px, py] = pos(...spec.goal);
    g.beginPath(); g.arc(px, py, Math.max(4, z * 0.7), 0, 7);
    if (sheet) { g.strokeStyle = "#12110f"; g.lineWidth = 4; g.stroke(); }
    g.strokeStyle = route; g.lineWidth = 2; g.stroke();
  }
  if (spec.player && vis(...spec.player)) {
    const [px, py] = pos(...spec.player), r = Math.max(3, z * 0.45);
    g.fillStyle = "#fff"; g.strokeStyle = neg; g.lineWidth = 2;
    g.fillRect(px - r, py - r, 2 * r, 2 * r); g.strokeRect(px - r, py - r, 2 * r, 2 * r);
  }
}

// ---------------------------------------------------------------- rows
function tipText(s) {
  const t = esc(s);
  return tipRe ? t.replace(tipRe, m => `<span class="tipn" data-tip="${m}">${m}</span>`) : t;
}
function row(r, first) {
  const [kind, v, gap, act] = r;
  const mt = first ? 0 : gap;
  const st = `style="margin-top:${mt}px"`;
  if (kind === "bar") return `<div class="rbar" ${st}><i style="width:${Math.round(100 * Math.max(0, Math.min(1, v)))}%"></i></div>`;
  if (kind === "gauge") {
    const [text, frac, style] = v;
    return `<div class="gauge" ${st}><div class="r ${style}">${tipText(text)}</div>
      <div class="rbar"><i style="width:${Math.round(100 * Math.max(0, Math.min(1, frac || 0)))}%"></i></div></div>`;
  }
  if (kind === "irow") {
    const [ic, tint, style, text] = v;
    return `<div class="irow" ${st}><span style="color:${esc(tint || "")}">${ic ? icon(ic === "trophy" ? "trophyf" : ic) : ""}</span>
      <div class="r ${style}">${tipText(text)}</div></div>`;
  }
  if (kind === "map") return `<canvas class="map" ${st} data-map='${esc(JSON.stringify(v))}'></canvas>`;
  return `<div class="r ${kind}" ${st} ${act ? `data-act="${esc(act)}"` : ""}>${tipText(v)}</div>`;
}
function rows(list) { return list.map((r, i) => row(r, i === 0)).join(""); }

function tool(ic, act, title) { return `<button class="ib" data-act="${act}" title="${title || ""}">${icon(ic)}</button>`; }
const TOOL_TITLES = {prev: "Previous step (Left)", next: "Next step (Right)", done: "Done / not done (D)", atlas: "Full-size map (F)",
  zoom: "Zoom", ach_prev: "Previous group", ach_next: "Next group"};

function modHTML(m) {
  if (m.compact && m.short) {
    const s = m.short;
    return `<div class="strip">${icon(s.icon)}<div class="t" ${s.tint ? `style="color:${esc(s.tint)}"` : ""}>${tipText(s.text)}</div>
      ${m.name === "map" ? tool("full", "atlas", TOOL_TITLES.atlas) : ""}
      ${tool("expand", "compact:" + m.name, "Full size")}</div><div class="sb">${rows(s.rows)}</div>`;
  }
  return `<div class="mh">${m.dot ? `<span class="dot ${m.dot}"></span>` : ""}<div class="t">${esc(m.title)}</div>
      ${m.collapsed ? "" : m.tools.map(([ic, a]) => tool(ic, a, TOOL_TITLES[a])).join("")}
      ${m.short ? tool("compact", "compact:" + m.name, "Compact") : ""}
      ${tool(m.collapsed ? "down" : "up", "fold:" + m.name, m.collapsed ? "Open" : "Fold")}
      ${tool("close", "close:" + m.name, m.name === "guide" ? "Close the overlay" : "Hide")}</div>
    <div class="mb">${rows(m.rows)}</div>`;
}

// ---------------------------------------------------------------- render
function render(model) {
  M = model;
  document.documentElement.dataset.theme = model.theme || "warm";
  document.body.style.setProperty("--fs", (model.fs * 1.4).toFixed(1) + "px");
  setAccent(document.documentElement, model.accent);
  const names = Object.keys(model.tips || {}).filter(n => n.length > 2).sort((a, b) => b.length - a.length);
  const key = names.join("|");
  if (key !== tipKey) {
    tipKey = key;
    tipRe = names.length ? new RegExp("\\b(" + names.map(n => esc(n).replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|") + ")\\b", "g") : null;
    for (const k in drawn) delete drawn[k];
  }
  document.body.classList.toggle("dock", model.dock);
  document.body.classList.toggle("free", !model.dock);
  const bar = `<div class="t ${model.dock ? "" : "pywebview-drag-region"}">${esc(model.title)}</div>
    <div class="now">${model.played ? `<span title="Play time of this game">${icon("clock")}${esc(model.played)}</span>` : ""}<b title="Time of day">${esc(model.clock)}</b></div>
    ${tool("compact", "compact", "Compact or full size, all modules (C)")}
    ${tool(model.sound ? "sound" : "mute", "sound", model.sound ? "Achievement sound on" : "Achievement sound off")}
    ${tool("menu", "menu", "More")}${tool("close", "quit", "Close the overlay")}`;
  if ($("#bar").dataset.k !== bar) { $("#bar").innerHTML = bar; $("#bar").dataset.k = bar; }
  if (!model.dock) $("#bar").classList.add("pywebview-drag-region"); else $("#bar").classList.remove("pywebview-drag-region");

  // the columns
  const mods = $("#mods");
  const ncol = model.dock ? model.cols : 1;
  let cols = [...mods.children];
  if (cols.length !== ncol) {
    mods.innerHTML = Array.from({length: ncol}, () => `<div class="col"></div>`).join("");
    cols = [...mods.children];
    for (const k in drawn) delete drawn[k];
  }
  const where = name => ncol === 2 ? (DOCK_ORDER[1].includes(name) ? 1 : 0) : 0;
  const seen = new Set();
  const counts = cols.map(() => 0);
  for (const m of model.modules) {
    seen.add(m.name);
    const ci = where(m.name), col = cols[ci];
    let el = document.getElementById("m-" + m.name);
    const js = JSON.stringify(m);
    if (!el) { el = document.createElement("div"); el.id = "m-" + m.name; }
    if (el.parentNode !== col || col.children[counts[ci]] !== el) col.insertBefore(el, col.children[counts[ci]] || null);
    counts[ci]++;
    if (drawn[m.name] !== js) {
      const sc = el.querySelector(".mb") ? el.querySelector(".mb").scrollTop : 0;
      drawn[m.name] = js;
      el.className = `mod ${m.name} ${m.list ? "list" : ""} ${m.collapsed ? "collapsed" : ""} ${m.compact && m.short ? "compact" : ""}`;
      el.innerHTML = modHTML(m);
      const mb = el.querySelector(".mb");
      if (mb) mb.scrollTop = sc;
    }
  }
  document.querySelectorAll(".mod").forEach(el => { if (!seen.has(el.id.slice(2))) { el.remove(); delete drawn[el.id.slice(2)]; } });
  requestAnimationFrame(layout);
}

function layout() {
  document.querySelectorAll("canvas.map").forEach(cv => {
    const spec = JSON.parse(cv.dataset.map), mod = cv.closest(".mod");
    const avail = cv.parentElement.clientWidth - (cv.closest(".mb") ? 0 : 20);
    let maxh = null;
    if (M.dock) {
      // the map may take what the fixed modules leave; a list in the same column keeps room for a few lines
      const col = mod.parentElement, isList = x => x.matches(".mod.list:not(.collapsed):not(.compact)");
      const others = [...col.children].filter(x => x !== mod).reduce((a, x) => a + (isList(x) ? 180 : x.offsetHeight) + 6, 0);
      maxh = Math.max(60, col.clientHeight - others - (mod.offsetHeight - cv.offsetHeight) - 4);
      if ([...col.children].some(isList)) maxh = Math.min(maxh, Math.floor(col.clientHeight * 0.6));
    }
    const sig = cv.dataset.map + "|" + avail + "|" + maxh;
    if (cv.dataset.sig !== sig) { cv.dataset.sig = sig; drawMap(cv, spec, Math.max(80, avail), maxh); }
  });
  if (!M.dock) {
    const h = Math.ceil($("#wrap").getBoundingClientRect().height);
    if (h !== lastH) { lastH = h; api().height(h); }
  }
}
window.addEventListener("resize", () => { if (M) { document.querySelectorAll("canvas.map").forEach(c => delete c.dataset.sig); layout(); } });
new ResizeObserver(() => { if (M) layout(); }).observe($("#wrap"));

// ---------------------------------------------------------------- pop-up
function popup(card) {
  const el = $("#pop");
  if (!card) { el.hidden = true; el.innerHTML = ""; return; }
  document.documentElement.dataset.theme = card.theme || "warm";
  el.hidden = false;
  el.style.animation = "none"; void el.offsetWidth; el.style.animation = "";
  el.innerHTML = `<div class="pc ${esc(card.style)}" style="--g:${esc(card.tint)}">
    <div class="b">${icon("trophyf")}</div>
    <div style="min-width:0"><div class="k">Achievement unlocked · ${card.count} of ${card.total}</div>
      <div class="t">${esc(card.title)}</div><div class="x">${esc(card.text)}</div></div>
    <div class="p num">+${card.points}</div></div>`;
}
$("#pop").addEventListener("click", () => api().action("toast_next"));

// ---------------------------------------------------------------- tips, menu, clicks, keys
document.addEventListener("mouseover", ev => {
  const t = ev.target.closest(".tipn"), tip = $("#tip");
  if (!t || !M || !M.tips[t.dataset.tip]) { tip.hidden = true; return; }
  const lines = M.tips[t.dataset.tip];
  tip.innerHTML = `<b>${esc(t.dataset.tip)}</b>${lines.map(l => `<div>${esc(l)}</div>`).join("")}`;
  tip.hidden = false;
  const r = t.getBoundingClientRect(), w = Math.min(300, innerWidth - 16);
  tip.style.maxWidth = w + "px";
  tip.style.left = Math.max(8, Math.min(r.left, innerWidth - tip.offsetWidth - 8)) + "px";
  const below = r.bottom + 6, h = tip.offsetHeight;
  tip.style.top = (below + h < innerHeight ? below : Math.max(8, r.top - h - 6)) + "px";
});

function showMenu(x, y) {
  const s = M.show, ck = on => `<span class="ck">${on ? icon("check") : ""}</span>`;
  const items = [["self", "Hero", s.self], ["battle", "Battle", s.battle], ["map", "Map", s.map], ["zoom", "Map close-up", s.zoom],
    ["loc", "Notes", s.loc], ["ach", "Achievements", s.ach], ["log", "Log", s.log]];
  if (M.tracker) items.splice(1, 0, ["tracker", "Closest trophies", s.tracker]);
  const menu = $("#menu");
  menu.innerHTML = items.map(([a, t, on]) => `<div class="mi" data-act="${a}">${ck(on)}${t}</div>`).join("") +
    `<hr><div class="mi" data-act="hide">${ck(false)}Fold all (H)</div><div class="mi" data-act="compact">${ck(false)}Compact all (C)</div>
     <div class="mi" data-act="atlas">${ck(false)}Full-size map (F)</div>
     <div class="mi" data-act="bigger">${ck(false)}Larger text</div><div class="mi" data-act="smaller">${ck(false)}Smaller text</div>
     <div class="mi" data-act="sound">${ck(M.sound)}Achievement sound</div><div class="mi" data-act="reset">${ck(false)}Reset the layout</div>
     <hr><div class="mi" data-act="quit">${ck(false)}Close the overlay</div>`;
  menu.hidden = false;
  menu.style.left = Math.max(4, Math.min(x, innerWidth - menu.offsetWidth - 4)) + "px";
  menu.style.top = Math.max(4, Math.min(y, innerHeight - menu.offsetHeight - 4)) + "px";
}
document.addEventListener("contextmenu", ev => { ev.preventDefault(); if (M) showMenu(ev.clientX, ev.clientY); });
document.addEventListener("click", ev => {
  const t = ev.target.closest("[data-act]");
  const menu = $("#menu");
  if (!t) { menu.hidden = true; return; }
  const a = t.dataset.act;
  if (a === "menu") { const r = t.getBoundingClientRect(); showMenu(r.right - 220, r.bottom + 4); return; }
  menu.hidden = true;
  api().action(a);
});
const KEYS = {ArrowRight: "next", ArrowLeft: "prev", d: "done", h: "hide", a: "auto", l: "loc", m: "map", s: "self", z: "zoom", c: "compact", f: "atlas"};
document.addEventListener("keydown", ev => {
  if (ev.key === "Escape") { $("#menu").hidden = true; return; }
  const a = KEYS[ev.key.length === 1 ? ev.key.toLowerCase() : ev.key];
  if (a && !ev.ctrlKey && !ev.altKey) api().action(a);
});

// the right edge: wider or narrower (free column only)
(() => {
  let x0 = 0, w0 = 0, last = 0, on = false;
  $("#grip").addEventListener("mousedown", ev => { on = true; x0 = ev.screenX; w0 = M ? M.width : 380; ev.preventDefault(); });
  window.addEventListener("mousemove", ev => {
    if (!on || Date.now() - last < 40) return;
    last = Date.now();
    api().width(w0 + ev.screenX - x0);
  });
  window.addEventListener("mouseup", ev => { if (on) { on = false; api().width(w0 + ev.screenX - x0); } });
})();

window.OV = {render, popup};
if (POPUP) document.body.classList.add("popup");
onBridge(() => api().hello());
