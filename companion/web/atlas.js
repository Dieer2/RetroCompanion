// The full-size map: every map of the game, marks with a status, filters, monster areas, the route.
// The data's shape is described in companion/atlas.py. Tile rows arrive once per map.
"use strict";
const $ = s => document.querySelector(s);
const api = () => window.pywebview.api;
const LABEL_Z = 12;               // the names of small things show from this zoom

let D = null, off = new Set(), accent = "#e3b84b";
const maps = {};                  // id -> merged map data (rows kept from the first time)
const tiles = {};                 // id -> canvas with one pixel per tile
const sheets = {};                // name of a set of squares -> tileSheet()
let chunks = {}, chunkOf = "";    // pieces of the shown map already drawn at the shown size
const zoom = {};                  // id -> pixels per tile
let shown = null, follow = true, sel = null, tile = null;
let ox = 0, oy = 0;               // where the map's corner is in the view

function css(v) { return getComputedStyle(document.documentElement).getPropertyValue(v).trim(); }
function tint(status) {
  return {now: [accent, accent], todo: [css("--text"), css("--text")], later: [css("--muted") + "99", css("--muted")],
    done: [css("--pos"), css("--text2")], optional: [css("--text2"), css("--text2")]}[status] || [css("--text2"), css("--text2")];
}
function runs(path) {
  const out = [];
  for (const p of path) {
    const l = out.length && out[out.length - 1][out[out.length - 1].length - 1];
    if (l && Math.abs(p[0] - l[0]) + Math.abs(p[1] - l[1]) <= 2) out[out.length - 1].push(p); else out.push([p]);
  }
  return out.filter(r => r.length >= 2);
}
function tileCanvas(id) {
  if (tiles[id]) return tiles[id];
  const mp = maps[id], w = mp.w, h = mp.h, c = document.createElement("canvas");
  c.width = w; c.height = h;
  const g = c.getContext("2d"), img = g.createImageData(w, h), rgb = {};
  for (const [ch, col] of Object.entries(mp.palette)) rgb[ch] = [1, 3, 5].map(i => parseInt(col.slice(i, i + 2), 16));
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const v = rgb[mp.rows[y][x]] || [0, 0, 0], o = (y * w + x) * 4;
    img.data[o] = v[0]; img.data[o + 1] = v[1]; img.data[o + 2] = v[2]; img.data[o + 3] = 255;
  }
  g.putImageData(img, 0, 0);
  return (tiles[id] = c);
}

const CHUNK = 32;                 // squares a side of one piece
function drawArt(g, sheet, z) {
  const mp = maps[shown], rows = mp.art || mp.rows, v = $("#view"), side = CHUNK * z;
  if (chunkOf !== shown + "|" + z) { chunks = {}; chunkOf = shown + "|" + z; }
  for (let cy = Math.max(0, Math.floor(-oy / side)); cy * CHUNK < mp.h && oy + cy * side < v.clientHeight; cy++)
    for (let cx = Math.max(0, Math.floor(-ox / side)); cx * CHUNK < mp.w && ox + cx * side < v.clientWidth; cx++) {
      const k = cx + "," + cy;
      if (!chunks[k]) {
        const nw = Math.min(CHUNK, mp.w - cx * CHUNK), nh = Math.min(CHUNK, mp.h - cy * CHUNK), c = document.createElement("canvas");
        c.width = nw * z; c.height = nh * z;
        sheet.area(c.getContext("2d"), rows, cx * CHUNK, cy * CHUNK, nw, nh, 0, 0, z);
        chunks[k] = c;
      }
      g.drawImage(chunks[k], ox + cx * side, oy + cy * side);
    }
}

// ---------------------------------------------------------------- data
function set(p) {
  accent = p.accent || accent;
  document.documentElement.dataset.theme = p.theme || "warm";
  setAccent(document.documentElement, accent);
  off = new Set(p.off);
  const d = p.data;
  for (const [k, s] of Object.entries(d.sheets || {})) sheets[k] = tileSheet(s);
  for (const [id, m] of Object.entries(d.maps)) maps[id] = Object.assign({}, maps[id] || {}, m);
  const moved = D && d.here !== D.here;
  D = d;
  if (!shown || !(shown in maps)) show(d.here in maps ? d.here : d.order[0], true);
  else if (moved && follow && d.here in maps) show(d.here, true);
  else draw();
  side();
}

function show(id, center) {
  shown = id; sel = null; tile = null;
  const mp = maps[id], v = $("#view");
  if (!(id in zoom)) zoom[id] = Math.max(1, Math.min(Math.floor(v.clientWidth / mp.w), Math.floor(v.clientHeight / mp.h), 40));
  if (center) {
    const pl = id === D.here ? D.player : null;
    centre(...(pl || [mp.w / 2, mp.h / 2]));
  }
  draw(); side();
}
function centre(tx, ty) {
  const z = zoom[shown], v = $("#view"), mp = maps[shown];
  ox = mp.w * z <= v.clientWidth ? (v.clientWidth - mp.w * z) / 2 : v.clientWidth / 2 - (tx * z + z / 2);
  oy = mp.h * z <= v.clientHeight ? (v.clientHeight - mp.h * z) / 2 : v.clientHeight / 2 - (ty * z + z / 2);
  clamp();
}
function clamp() {
  const z = zoom[shown], v = $("#view"), mp = maps[shown], W = mp.w * z, H = mp.h * z;
  ox = W <= v.clientWidth ? (v.clientWidth - W) / 2 : Math.min(0, Math.max(v.clientWidth - W, ox));
  oy = H <= v.clientHeight ? (v.clientHeight - H) / 2 : Math.min(0, Math.max(v.clientHeight - H, oy));
}

// ---------------------------------------------------------------- drawing
function marker(g, x, y, r, status, kind) {
  const col = tint(status)[0], dark = "#12110f";
  g.lineWidth = 1.5; g.setLineDash([]);
  if (status === "info") {
    if (kind === "chest") { g.fillStyle = "#f2c14e"; g.strokeStyle = dark; g.fillRect(x - r * .7, y - r * .7, r * 1.4, r * 1.4); g.strokeRect(x - r * .7, y - r * .7, r * 1.4, r * 1.4); }
    else { g.fillStyle = css("--card"); g.strokeStyle = css("--text"); g.beginPath(); g.moveTo(x, y - r); g.lineTo(x + r, y); g.lineTo(x, y + r); g.lineTo(x - r, y); g.closePath(); g.fill(); g.stroke(); }
    return;
  }
  g.beginPath(); g.arc(x, y, r, 0, 7);
  if (status === "done") {
    g.fillStyle = dark; g.fill(); g.strokeStyle = col; g.stroke();
    g.beginPath(); g.moveTo(x - r * .45, y + r * .05); g.lineTo(x - r * .1, y + r * .4); g.lineTo(x + r * .5, y - r * .35); g.stroke();
  } else if (status === "optional") {
    g.fillStyle = dark; g.fill(); g.setLineDash([2, 2]); g.strokeStyle = col; g.stroke(); g.setLineDash([]);
  } else {
    if (status === "now") { g.save(); g.beginPath(); g.arc(x, y, r + 4, 0, 7); g.strokeStyle = col; g.lineWidth = 2; g.stroke(); g.restore(); g.beginPath(); g.arc(x, y, r, 0, 7); }
    g.fillStyle = col; g.fill(); g.strokeStyle = dark; g.lineWidth = 1; g.stroke();
  }
}
// behind a name on a map drawn with the game's squares: those are too lively to read on
function plate(g, x, y, w, h) {
  g.save(); g.globalAlpha = .78; g.fillStyle = "#12110f";
  g.beginPath(); g.roundRect(x - 4, y - 1, w + 8, h + 1, 4); g.fill(); g.restore();
}
function label(g, x, y, text, col, size, align) {
  g.font = `${size}px Roboto, sans-serif`; g.textAlign = align || "left"; g.textBaseline = "top";
  g.lineWidth = 3; g.strokeStyle = "#12110f"; g.lineJoin = "round"; g.strokeText(text, x, y);
  g.fillStyle = col; g.fillText(text, x, y);
}
function marks() { return (maps[shown].marks || []).filter(m => !off.has(m.kind)); }
function selected() {
  if (!sel || sel[0] !== shown) return null;
  return (maps[shown].marks || []).find(m => m.x === sel[1] && m.y === sel[2] && m.name === sel[3]) || null;
}

function draw() {
  if (!D || !shown) return;
  const v = $("#view"), cv = $("#cv"), dpr = devicePixelRatio || 1;
  cv.width = v.clientWidth * dpr; cv.height = v.clientHeight * dpr;
  cv.style.width = v.clientWidth + "px"; cv.style.height = v.clientHeight + "px";
  const g = cv.getContext("2d");
  g.setTransform(dpr, 0, 0, dpr, 0, 0);
  g.imageSmoothingEnabled = false;
  const mp = maps[shown], z = zoom[shown];
  const sheet = z >= ART_Z ? sheets[mp.tiles] : null;
  if (sheet) { ox = Math.round(ox); oy = Math.round(oy); drawArt(g, sheet, z); }
  else g.drawImage(tileCanvas(shown), ox, oy, mp.w * z, mp.h * z);
  const pos = (x, y) => [ox + x * z + z / 2, oy + y * z + z / 2];
  for (const [x, y, c, ch] of mp.rects || []) tileChange(g, sheet, ch, c, ox + x * z, oy + y * z, z);
  if (!off.has("zone")) {
    g.setLineDash([4, 4]); g.strokeStyle = "#12110f"; g.lineWidth = 1;
    for (const [x0, y0, x1, y1] of mp.areas || []) g.strokeRect(ox + x0 * z + .5, oy + y0 * z + .5, (x1 - x0 + 1) * z, (y1 - y0 + 1) * z);
    g.setLineDash([]);
  }
  if (!off.has("route")) for (const piece of mp.paths || []) {
    for (const [w, c] of [[Math.max(4, Math.floor(z / 3) + 2), "#12110f"], [Math.max(2, Math.floor(z / 3)), css("--route")]]) {
      g.lineWidth = w; g.strokeStyle = c; g.lineCap = g.lineJoin = "round";
      g.beginPath(); piece.forEach(([x, y], i) => { const [px, py] = pos(x, y); i ? g.lineTo(px, py) : g.moveTo(px, py); }); g.stroke();
    }
  }
  const sm = selected(), r = Math.max(4, Math.min(8, z * .6)), ms = marks();
  for (const m of [...ms].sort((a, b) => (["now", "todo"].includes(a.status) ? 1 : 0) - (["now", "todo"].includes(b.status) ? 1 : 0))) {
    const [px, py] = pos(m.x, m.y);
    marker(g, px, py, m.status === "info" ? r * .8 : r, m.status, m.kind);
    if (m === sm) { g.setLineDash([3, 3]); g.strokeStyle = css("--text"); g.lineWidth = 1; g.beginPath(); g.arc(px, py, r + 7, 0, 7); g.stroke(); g.setLineDash([]); }
  }
  if (!off.has("names")) {
    const taken = ms.map(m => { const [px, py] = pos(m.x, m.y); return [px - r, py - r, px + r, py + r]; });
    const rank = {now: 0, todo: 1, done: 2, optional: 3, later: 4};
    const order = [...ms].sort((a, b) => ((a !== sm) - (b !== sm)) || (!a.label - !b.label) || ((rank[a.status] ?? 5) - (rank[b.status] ?? 5)));
    for (const m of order) {
      const must = m.label || m === sm;
      if (!(must || z >= LABEL_Z)) continue;
      const size = m.label ? 13 : 12;
      g.font = `${size}px Roboto, sans-serif`;
      const tw = g.measureText(m.name).width, th = size + 3, [px, py] = pos(m.x, m.y);
      const spots = [[px + r + 5, py - th / 2], [px - r - 5 - tw, py - th / 2], [px - tw / 2, py + r + 3], [px - tw / 2, py - r - 3 - th]];
      const ok = spots.filter(([x, y]) => !taken.some(q => x < q[2] && q[0] < x + tw && y < q[3] && q[1] < y + th));
      if (!ok.length && !must) continue;
      const [x, y] = (ok.length ? ok : spots)[0];
      taken.push([x, y, x + tw, y + th]);
      if (sheet) plate(g, x, y, tw, th);
      label(g, x, y, m.name, tint(m.status)[1], size);
    }
  }
  const pl = shown === D.here ? D.player : null;
  if (pl) {
    const [px, py] = pos(...pl), q = Math.max(4, Math.min(9, z * .5));
    g.fillStyle = "#fff"; g.strokeStyle = css("--neg"); g.lineWidth = 2;
    g.fillRect(px - q, py - q, 2 * q, 2 * q); g.strokeRect(px - q, py - q, 2 * q, 2 * q);
    if (!off.has("names")) { if (sheet) plate(g, px - 11, py - q - 19, 22, 16); label(g, px, py - q - 18, "You", "#ffffff", 12, "center"); }
  }
}

// ---------------------------------------------------------------- the column beside the map
function side() {
  if (!D) return;
  const mp = maps[shown], sm = selected(), legend = Object.fromEntries(D.legend || []);
  let name, state, lines, link = "", status;
  if (sm) {
    name = sm.name; status = sm.status; state = legend[sm.status] || ""; lines = sm.lines || [];
    if (sm.goto in maps) link = "Open the map of " + maps[sm.goto].name;
  } else if (tile) {
    name = mp.name; state = `tile ${tile[0]}, ${tile[1]}`;
    lines = (mp.areas || []).filter(([x0, y0, x1, y1]) => x0 <= tile[0] && tile[0] <= x1 && y0 <= tile[1] && tile[1] <= y1).flatMap(a => a[4]);
    if (!lines.length) lines = ["Nothing marked on this tile"];
  } else { name = mp.name; status = mp.status; state = legend[mp.status] || ""; lines = mp.notes || []; }
  $("#det").innerHTML = `<h2>${esc(name)}</h2>${state ? `<div class="st" style="color:${tint(status)[1]}">${esc(state)}</div>` : ""}
    ${lines.map(l => `<p>${esc(l)}</p>`).join("")}${link ? `<span class="lnk" id="golink">${esc(link)}</span>` : ""}`;
  const gl = $("#golink");
  if (gl) gl.onclick = openLink;
  const fl = (D.filters || []).map(([k, t]) => `<label><input type="checkbox" data-f="${esc(k)}" ${off.has(k) ? "" : "checked"}>${esc(t)}</label>`).join("");
  if ($("#flt").dataset.k !== fl) { $("#flt").innerHTML = fl; $("#flt").dataset.k = fl; }
  const ml = D.order.map(id => `<div data-m="${esc(id)}" class="${id === shown ? "on" : ""}" style="color:${tint(maps[id].status)[1]}">
    <span>${esc(maps[id].name)}</span>${id === D.here ? "<small>you are here</small>" : ""}</div>`).join("");
  if ($("#maps").dataset.k !== ml) {
    $("#maps").innerHTML = ml; $("#maps").dataset.k = ml;
    const on = $("#maps .on"); if (on) on.scrollIntoView({block: "nearest"});
  }
  const lg = (D.legend || []).map(([s, t]) => `<span><canvas width="16" height="16" data-s="${esc(s)}"></canvas>${esc(t)}</span>`).join("");
  if ($("#leg").dataset.k !== lg) {
    $("#leg").innerHTML = lg; $("#leg").dataset.k = lg;
    document.querySelectorAll("#leg canvas").forEach(c => marker(c.getContext("2d"), 8, 8, 5, c.dataset.s, "place"));
  }
}
function openLink() {
  const sm = selected();
  if (sm && sm.goto in maps) { follow = false; show(sm.goto, true); }
}

// ---------------------------------------------------------------- pointer, keys
const view = $("#view");
let down = null, moved = false;
view.addEventListener("mousedown", ev => { down = [ev.clientX, ev.clientY, ox, oy]; moved = false; view.classList.add("drag"); });
window.addEventListener("mousemove", ev => {
  if (!down) return;
  if (Math.abs(ev.clientX - down[0]) + Math.abs(ev.clientY - down[1]) > 4) moved = true;
  if (moved) { ox = down[2] + ev.clientX - down[0]; oy = down[3] + ev.clientY - down[1]; clamp(); draw(); }
});
window.addEventListener("mouseup", ev => {
  if (!down) return;
  view.classList.remove("drag");
  const was = down; down = null;
  if (moved || ev.target.closest("#tools")) return;
  const r = view.getBoundingClientRect(), z = zoom[shown];
  const px = ev.clientX - r.left - ox, py = ev.clientY - r.top - oy;
  let best = null, bd = Math.max(14, z) ** 2;
  for (const m of marks()) {
    const d = (m.x * z + z / 2 - px) ** 2 + (m.y * z + z / 2 - py) ** 2;
    if (d < bd) { best = m; bd = d; }
  }
  const tx = Math.floor(px / z), ty = Math.floor(py / z), mp = maps[shown];
  sel = best ? [shown, best.x, best.y, best.name] : null;
  tile = !best && tx >= 0 && ty >= 0 && tx < mp.w && ty < mp.h ? [tx, ty] : null;
  draw(); side();
});
view.addEventListener("dblclick", openLink);
function zoomBy(d, cx, cy) {
  const mp = maps[shown], z0 = zoom[shown], top = Math.max(2, Math.min(40, Math.floor(2600 / Math.max(mp.w, mp.h))));
  const z = Math.max(1, Math.min(top, z0 + d * (z0 < 8 ? 1 : z0 < 20 ? 2 : 4)));
  if (z === z0) return;
  const v = view.getBoundingClientRect();
  cx = cx === undefined ? v.width / 2 : cx; cy = cy === undefined ? v.height / 2 : cy;
  const tx = (cx - ox) / z0, ty = (cy - oy) / z0;          // the tile under the pointer stays put
  zoom[shown] = z; ox = cx - tx * z; oy = cy - ty * z; clamp(); draw();
}
view.addEventListener("wheel", ev => { ev.preventDefault(); const r = view.getBoundingClientRect(); zoomBy(ev.deltaY < 0 ? 1 : -1, ev.clientX - r.left, ev.clientY - r.top); }, {passive: false});
document.addEventListener("keydown", ev => {
  if (ev.key === "Escape" || ev.key === "f" || ev.key === "F") api().close();
  else if (ev.key === "+" || ev.key === "=") zoomBy(1);
  else if (ev.key === "-") zoomBy(-1);
});
document.addEventListener("change", ev => {
  const k = ev.target.dataset.f;
  if (k === undefined) return;
  ev.target.checked ? off.delete(k) : off.add(k);
  api().off([...off]); draw();
});
document.addEventListener("click", ev => {
  const m = ev.target.closest("[data-m]");
  if (m) { follow = false; show(m.dataset.m, true); return; }
  const t = ev.target.closest("[data-t]");
  if (!t) return;
  if (t.dataset.t === "in") zoomBy(1); else if (t.dataset.t === "out") zoomBy(-1);
  else if (t.dataset.t === "here") { follow = true; if (D.here in maps) show(D.here, true); }
  else if (t.dataset.t === "close") api().close();
});
$("#tools").innerHTML = `<button class="ib" data-t="here" title="Where you are">${icon("pin")}</button>
  <button class="ib" data-t="out" title="Zoom out (-)">${icon("minus")}</button><button class="ib" data-t="in" title="Zoom in (+)">${icon("plus")}</button>
  <button class="ib" data-t="close" title="Close (Esc)">${icon("close")}</button>`;
window.addEventListener("resize", () => { if (shown) { clamp(); draw(); } });

window.AT = {set};
onBridge(() => api().hello());
