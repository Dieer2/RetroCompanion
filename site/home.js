"use strict";
(() => {
const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const still = matchMedia("(prefers-reduced-motion:reduce)").matches;
const put = (el, t) => { if (el.textContent !== t) el.textContent = t; };
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));

/* rolling figures: a column of digits per place, moved with a transform */
function roll(el, n) {
  const s = String(n); if (el.dataset.v === s) return; el.dataset.v = s; el.setAttribute("aria-label", s);
  while (el.children.length > s.length) el.firstChild.remove();
  while (el.children.length < s.length) { const c = document.createElement("span"); c.setAttribute("aria-hidden", "true"); c.innerHTML = "0123456789".replace(/./g, "<i>$&</i>"); el.prepend(c); }
  [...s].forEach((d, i) => { el.children[i].style.transform = `translateY(${-d * 10}%)`; });
}

/* ---------- the recording and its modules ---------- */
const C = D.clip, clip = $("#clip"), full = []; let acc = {}, log = [], won = false, castle = false;
for (const [t, ch] of C.tl) { acc = {...acc, ...ch};
  if (acc.b) won = true; else if (won) { log = ["Won the battle", ...log]; won = false; }
  if (acc.loc.startsWith("Cannock") && !castle) { castle = true; log = ["Entered Cannock Castle", ...log]; }
  full.push([t, {...acc, log}]); }
const img = n => { const i = new Image(); i.src = n; i.onload = () => { last = -1; seen = {}; tick(); }; return i; };
const world = img("/img/home/m-world.png"), cast = img("/img/home/m-castle.png"), mc = $("#map").getContext("2d");
function drawMap(m) {
  const S = 420, z = S / m.vw, im = m.w ? world : cast, [ox, oy] = m.w ? C.origin : [0, 0]; mc.imageSmoothingEnabled = false;
  mc.fillStyle = "#000"; mc.fillRect(0, 0, S, S);
  if (im.complete && im.width) mc.drawImage(im, m.x0 - ox, m.y0 - oy, m.vw, m.vh, 0, 0, S, S);
  const p = ([x, y]) => [(x - m.x0 + .5) * z, (y - m.y0 + .5) * z];
  mc.lineJoin = mc.lineCap = "round"; mc.strokeStyle = "#7fd6e0"; mc.lineWidth = 4; mc.beginPath(); m.path.forEach((q, i) => mc[i ? "lineTo" : "moveTo"](...p(q))); mc.stroke();
  if (m.goal) { mc.beginPath(); mc.arc(...p(m.goal), 11, 0, 7); mc.lineWidth = 3; mc.stroke(); }
  const [x, y] = p(m.player); mc.fillStyle = "#fff"; mc.strokeStyle = "#ef5b5b"; mc.lineWidth = 4; mc.fillRect(x - 7, y - 7, 14, 14); mc.strokeRect(x - 7, y - 7, 14, 14);
}
const hex = $("#hex"); for (let i = 0; i < 64; i++) hex.append(document.createElement("b")); const KEY = [0x16, 0x17, 0x31]; KEY.forEach(k => hex.children[k].className = "k");
let last = -1, seen = {};
function show(i) {
  const v = full[i][1];
  put($("#g-step"), v.step); put($("#g-ch"), v.ch); put($("#g-t"), v.t); put($("#g-l"), v.l.join(" ")); put($("#g-nav"), v.nav[0] || "");
  put($("#h-loc"), v.loc.replace(/  /g, " ")); put($("#h-t"), v.hp[0].replace(/  /g, " · ")); $("#h-b").style.transform = `scaleX(${v.hp[1]})`; put($("#h-x"), v.gold + (v.xp[0] ? " · " + v.xp[0].match(/\d+ XP to Lv \d+/)[0] : ""));
  const b = v.b; $("#bm").classList.toggle("on", !!b);
  if (b && seen.b !== b) { put($("#b-t"), b.t); const g = $("#b-g");
    while (g.children.length > b.g.length) g.lastChild.remove();
    while (g.children.length < b.g.length) g.insertAdjacentHTML("beforeend", '<div class="gauge"><span></span><div class="bar"><i></i></div></div>');
    b.g.forEach((q, k) => { put(g.children[k].firstChild, q[0].replace("   ", " · ")); g.children[k].querySelector("i").style.transform = `scaleX(${q[1]})`; }); put($("#b-r"), b.r[0] + ". " + b.r[1]); }
  put($("#n-t"), v.n[0] || "Nothing to add about this place");
  if (seen.map !== v.map) drawMap(v.map);
  if (seen.log !== v.log) $("#lg").innerHTML = v.log.length ? v.log.map(x => `<li>${x}</li>`).join("") : "<li>Nothing has happened yet</li>";
  if (seen.ram !== v.ram) for (let k = 0; k < 64; k++) { const h = v.ram.substr(k * 2, 2).toUpperCase(), c = hex.children[k]; if (c.textContent !== h) { c.textContent = h; if (!KEY.includes(k) && last >= 0) { c.classList.remove("f"); if (hexOn) { void c.offsetWidth; c.classList.add("f"); } } } }
  put($("#r-map"), v.loc.split("  ")[0]); const go = /Route: (\d+)/.exec(v.nav.join(" ")); if (go) roll($("#r-x"), +go[1]); roll($("#r-y"), +v.hp[0].match(/Lv (\d+)/)[1]); roll($("#r-hp"), +v.hp[0].match(/HP (\d+)/)[1]);
  seen = v;
}
const caps = $$("#chap [data-c]"), mini = $("#mini").getContext("2d"); let stageOn = false, hexOn = false, want = !still;
function tick() {
  const t = clip.currentTime; let i = full.length - 1; while (i && full[i][0] > t) i--;
  if (i !== last) { show(i); last = i; }
  $("#g-done").classList.toggle("on", C.doneAt != null && t > C.doneAt - .9 && t < C.doneAt + .9);
  caps.forEach((c, k) => { const a = C.ch[k], z = C.ch[k + 1] || C.len, on = t >= a && t < z; c.classList.toggle("on", on); c.lastChild.style.setProperty("--f", clamp((t - a) / (z - a), 0, 1).toFixed(3)); });
  if (hexOn && clip.readyState > 1) mini.drawImage(clip, 0, 0, 248, 224);
}
const post = new Image(); post.onload = () => mini.drawImage(post, 0, 0, 248, 224); post.src = "/img/home/poster.png";
function loop() { tick(); if (!clip.paused) setTimeout(() => requestAnimationFrame(loop), 40); }
clip.addEventListener("play", () => { $("#chap").classList.remove("paused"); loop(); }); clip.addEventListener("pause", () => $("#chap").classList.toggle("paused", !want)); clip.addEventListener("seeked", tick);
clip.addEventListener("ended", () => { clip.currentTime = 0; run(); });
function run() { if (want && (stageOn || hexOn)) { if (!clip.src) { clip.src = "/img/home/clip.mp4"; clip.preload = "auto"; } clip.play().catch(() => {}); } else clip.pause(); }
$("#pp").onclick = () => { want = clip.paused; $("#pp").setAttribute("aria-label", want ? "Pause the recording" : "Play the recording"); $("#chap").classList.toggle("paused", !want); run(); };
caps.forEach((c, k) => c.onclick = () => { want = true; run(); const go = () => { clip.currentTime = C.ch[k] + .05; }; clip.readyState ? go() : clip.addEventListener("loadedmetadata", go, {once: true}); });
const watch = (el, f, o) => new IntersectionObserver(e => f(e[e.length - 1].isIntersecting), o).observe(el);
tick(); if (still) $("#chap").classList.add("paused");
const start = () => { watch($("#stage"), v => { stageOn = v; run(); }); watch($("#reads"), v => { hexOn = v; run(); }); };
document.readyState === "complete" ? start() : addEventListener("load", start);

/* ---------- tiles behind the headline: lit where the pointer goes ---------- */
if (!still && matchMedia("(hover:hover)").matches) {
  const cv = $(".tiles"), g = cv.getContext("2d"), T = 40; let W, H, cells = new Map(), on = false;
  const size = () => { W = cv.width = cv.clientWidth; H = cv.height = cv.clientHeight; }; size(); addEventListener("resize", size);
  const paint = () => { g.clearRect(0, 0, W, H); for (const [k, a] of cells) { const [x, y] = k.split(","); g.fillStyle = `rgba(150,115,255,${a * .5})`; g.fillRect(x * T + 1, y * T + 1, T - 2, T - 2); a < .02 ? cells.delete(k) : cells.set(k, a * .94); } if (cells.size) requestAnimationFrame(paint); else on = false; };
  $(".hero").addEventListener("pointermove", e => { const r = cv.getBoundingClientRect(), x = Math.floor((e.clientX - r.left) / T), y = Math.floor((e.clientY - r.top) / T); if (y * T > H) return;
    [[0, 0, 1], [1, 0, .4], [-1, 0, .4], [0, 1, .4], [0, -1, .4]].forEach(([a, b, s]) => { const k = (x + a) + "," + (y + b); cells.set(k, Math.max(cells.get(k) || 0, s)); }); if (!on) { on = true; requestAnimationFrame(paint); } });
}

/* ---------- 32 steps on one scroll ---------- */
const GAMES = [["Dragon Warrior", D.s1, 120, "/img/home/w1.png", [43, 43]], ["Dragon Warrior II", D.s2, 256, "/img/home/w2.png", [213, 59]]];
const walk = $("#walkthrough"), you = $("#w-you"), pins = $("#w-pins"), pick = $("#pick"), NS = "http://www.w3.org/2000/svg"; let S, N, pos, spots, li, cur = -1;
function load(k) { const g = GAMES[k]; let at = g[4]; S = g[1]; N = g[2]; pos = S.map(s => at = s[3] || at); spots = new Map(); cur = -1; const u = N / 120;
  $("#w-img").src = g[3]; $("#w-svg").setAttribute("viewBox", `0 0 ${N} ${N}`); pins.textContent = ""; $("#w-svg").style.setProperty("--u", u); put($("#w-of"), S.length + "");
  pos.forEach((p, i) => { const k = p.join(); if (!spots.has(k)) { const c = document.createElementNS(NS, "circle"); c.setAttribute("cx", p[0] + .5); c.setAttribute("cy", p[1] + .5); c.setAttribute("r", 1.7 * u); pins.append(c); spots.set(k, [c, i]); } });
  $("#wheel").innerHTML = S.map(s => `<li>${s[0].replace(/&/g, "&amp;")}</li>`).join(""); li = [...$("#wheel").children];
  pick.style.setProperty("--i", k); [...pick.children].forEach((b, n) => { b.setAttribute("aria-checked", n === k); b.tabIndex = n === k ? 0 : -1; }); place(); }
function place() { const r = walk.getBoundingClientRect(); step(clamp(Math.floor(-r.top / (r.height - innerHeight) * S.length), 0, S.length - 1)); }
function step(i) { if (i === cur) return; cur = i; const s = S[i], p = pos[i], side = you.parentNode.clientWidth - 20;
  put($("#w-n"), i + 1 + ""); put($("#w-ch"), s[1].split("· ")[1] || s[1]); put($("#w-t"), s[0]); put($("#w-l"), s[2]); $("#w-b").style.transform = `scaleX(${(i + 1) / S.length})`;
  $("#wheel").style.transform = `translateY(${-44 * i}px)`; li.forEach((l, k) => l.className = k < i ? "d" : k === i ? "on" : "");
  you.style.transform = `translate(${(p[0] + .5) / N * side}px,${(p[1] + .5) / N * side}px)`; put($("#w-name"), s[4] || "");
  const r = pos.slice(0, i + 1); $("#w-p").setAttribute("d", "M" + r.map(q => (q[0] + .5) + " " + (q[1] + .5)).join("L")); for (const [c, k] of spots.values()) c.setAttribute("class", k < i ? "d" : ""); }
addEventListener("resize", () => { cur = -1; place(); });
GAMES.forEach((g, i) => { const b = document.createElement("button"); b.type = "button"; b.textContent = g[0]; b.setAttribute("role", "radio"); b.onclick = () => load(i); pick.append(b); });
pick.addEventListener("keydown", e => { if (/^Arrow/.test(e.key)) { e.preventDefault(); const i = pick.children[0].tabIndex ? 0 : 1; load(i); pick.children[i].focus(); } });

/* ---------- the plan's small pictures ---------- */
const TOWER = ["..r.......r..", ".rr......rr..", "..r.......r..", ".www.www.www.", ".wwwwwwwwwww.", ".wwwwwwwwwww.", ".wwlwwwwwlww.", ".wwwwwdwwwww.", "ggwwwdddwwwgg", "gggggdddggggg"], COL = {r: "#ff7a6b", w: "#8d7fc4", l: "#f2c14e", d: "#241a40", g: "#3f9b63"};
let bn = 0; for (let y = TOWER.length - 1; y >= 0; y--) [...TOWER[y]].forEach((c, x) => { if (c === ".") return; const b = document.createElement("i"); b.style.cssText = `--b:${COL[c]};--n:${bn++};grid-column:${x + 1};grid-row:${y + 1}`; $(".build").append(b); });
$$(".pic").forEach(p => watch(p, v => p.classList.toggle("in", v)));

/* ---------- armor ---------- */
const ARM = ["Leather Armor", "Full Plate", "Erdrick's Armor"], seg = $("#seg");
ARM.forEach((a, i) => { const b = document.createElement("button"); b.type = "button"; b.textContent = a.replace("'", "’"); b.setAttribute("role", "radio"); b.onclick = () => wear(i); seg.append(b); });
seg.addEventListener("keydown", e => { const d = {ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1}[e.key]; if (d) { e.preventDefault(); const i = (armI + d + 3) % 3; wear(i); seg.children[i].focus(); } });
let armI = 0;
function wear(i) { armI = i; const r = D.armor[ARM[i]].rows, f = re => { for (const x of r) { const m = String(x).match(re); if (m) return m; } };
  seg.style.setProperty("--i", i); [...seg.children].forEach((b, k) => { b.setAttribute("aria-checked", k === i); b.tabIndex = k === i ? 0 : -1; });
  const w = +f(/one turn: (\d+)/)[1], h = +f(/and (\d+) HEALMORE/)[1], m = +f(/enough for (\d+)/)[1]; roll($("#f-w"), w); roll($("#f-h"), h); roll($("#f-m"), m);
  put($("#f-v"), h > m ? "Too few heals. It will be close." : "Enough heals to finish him."); $("#f-v").classList.toggle("good", h <= m);
  put($("#f-p"), `Fight every turn, and heal when your HP is ${w} or lower. His fire does ${f(/\((\d+-\d+) damage/)[1].replace("-", " to ")}.`); }
wear(0);

/* ---------- trophies ---------- */
const wall = $("#wall"), G = p => p < 15 ? ["bronze", "#cf9763"] : p < 30 ? ["silver", "#c9ced8"] : ["gold", "#e9bf55"], cup = $(".cup").innerHTML; let pts = 0, popT;
D.ach.forEach(([t, p, x], i) => { const b = document.createElement("button"); b.type = "button"; b.style.setProperty("--g", G(p)[1]); b.setAttribute("aria-label", `${t}, ${p} points`); b.innerHTML = cup; b.onclick = () => earn(b, i, true); wall.append(b); });
const floor = n => 50 * n * (n - 1);
function score() { let n = 1; while (floor(n + 1) <= pts) n++; roll($("#pt"), pts); roll($("#lv"), n); $("#ring").style.strokeDasharray = `${(pts - floor(n)) / (floor(n + 1) - floor(n)) * 100} 100`; }
function earn(b, i, say) { const [t, p, x] = D.ach[i]; if (!b.classList.contains("e")) { b.classList.add("e"); pts += p; score(); }
  if (!say) return; const o = $("#pop"); o.style.setProperty("--g", G(p)[1]); put($("#p-g"), (i < D.n1 ? "Dragon Warrior" : "Dragon Warrior II") + ", " + G(p)[0]); put($("#p-t"), t); put($("#p-x"), x || "A hidden one. Find out in the game"); put($("#p-p"), "+" + p); o.classList.add("on"); clearTimeout(popT); popT = setTimeout(() => o.classList.remove("on"), 3600); }
score(); let shown = false;
watch(wall, v => { if (v && !shown) { shown = true; [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 50, 51].forEach((i, k) => setTimeout(() => earn(wall.children[i], i, false), still ? 0 : 300 + k * 90)); } }, {threshold: .3});

/* ---------- players ---------- */
fetch("/api/leaderboard?limit=50").then(r => r.json()).then(d => { const P = d.players || [];
  P.forEach(p => { const tr = document.createElement("tr"); [p.rank, p.name, `${p.level}, ${p.title}`, p.points.toLocaleString("en-US")].forEach((x, i) => { const td = document.createElement("td"); if (i === 1 && p.page) { const a = document.createElement("a"); a.href = "/p/" + p.page; a.textContent = x; td.append(a); } else td.textContent = x; if (i === 1 && p.supporter) { const s = document.createElement("small"); s.className = "sup"; s.textContent = "supporter"; td.append(s); } if (i === 3) td.className = "n"; tr.append(td); }); $("#rows").append(tr); });
  put($("#b-n"), P.length ? (d.total > 9 ? d.total + " players so far. " : "") + "The server counts the points, so nobody can type in their own." : "Nobody is on the board yet. Your first achievement puts you on it."); }).catch(() => put($("#b-n"), "The leaderboard did not load. Reload the page in a minute."));

/* ---------- scroll: header, the 32 steps, the page's own strip ---------- */
const secs = $$("[data-step]"), nav = $$(".top nav a"), pill = $("#pill"), bar = $("#pl-b"); let off = false, q = false, now = -1, tickT;
function scroll() { q = false; const y = scrollY, h = innerHeight; $(".top").classList.toggle("on", y > 20);
  const r = walk.getBoundingClientRect(); if (r.top < h && r.bottom > 0) place();
  let k = 0; const tops = secs.map(s => s.getBoundingClientRect().top); tops.forEach((t, i) => { if (t < h * .45) k = i; });
  pill.classList.toggle("on", !off && y > h * .5 && k < secs.length - 1);
  if (k !== now) { const fwd = k > now && now >= 0; now = k; const set = () => { put($("#pl-n"), `This page, step ${now + 1} of ${secs.length}`); $("#pl-n").dataset.s = `${now + 1} of ${secs.length}`; put($("#pl-t"), secs[now].dataset.step); $(".tick").classList.remove("ok"); };
    clearTimeout(tickT); if (fwd && !still) { $(".tick").classList.add("ok"); tickT = setTimeout(set, 650); } else set();
    nav.forEach(a => { const s = $(a.getAttribute("href")); a.classList.toggle("on", s === secs[k]); }); }
  const nx = tops[k + 1]; put($("#pl-r"), nx == null ? "" : `Route: ${Math.max(.1, (nx - h * .45) / h).toFixed(1)} screens`); bar.style.transform = `scaleX(${y / (document.documentElement.scrollHeight - h)})`; }
$("#pl-x").onclick = () => { off = true; scroll(); };
addEventListener("scroll", () => { if (!q) { q = true; requestAnimationFrame(scroll); } }, {passive: true}); load(0); scroll();
$$(".reads h2,.three>div,.foe,.ftext,.goals article,.trohead,.lib h2,.lib .lead,.g,.gl li,.three3 li").forEach(e => e.classList.add("up"));
})();
