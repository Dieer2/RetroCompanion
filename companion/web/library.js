// The library window. Python hands over the whole model (RC.model) whenever it changes; the page
// redraws only the parts whose data changed, so scrolling, hover and typing are not disturbed.
// Other data (profile, settings, ideas...) is asked for when a page opens; answers that take a
// while come back through RC.event.
"use strict";
const $ = (s, el) => (el || document).querySelector(s);
const api = () => window.pywebview.api;

let M = null;                 // the model
let view = "game";            // game | profile | settings | ideas | news | board | update
let tab = "walk";
const parts = {};             // part id -> the JSON it was drawn from
const opened = new Set();     // walkthrough steps opened by hand
const images = {};            // image key -> data URL (or a promise of one)
let resetArmed = 0;
let entered = null;           // the game whose page has come in
let form = null;              // the account form on screen: {mode, email}

// ---------------------------------------------------------------- pictures
function image(key) {
  if (!key) return Promise.resolve("");
  if (!(key in images)) images[key] = api().image(key).then(u => (images[key] = u || ""));
  return Promise.resolve(images[key]);
}
function fillImages(root) {
  root.querySelectorAll("[data-img]").forEach(el => {
    const key = el.dataset.img;
    image(key).then(u => {
      if (!u || el.dataset.img !== key) return;
      if (el.tagName === "IMG") el.src = u; else el.style.backgroundImage = `url("${u}")`;
      el.hidden = false;
    });
  });
}

// ---------------------------------------------------------------- drawing in parts
function part(el, data, draw) {
  const id = el.id, js = JSON.stringify(data);
  if (parts[id] === js && el.childNodes.length) return;
  parts[id] = js;
  el.innerHTML = draw(data);
  fillImages(el);
}
function forget(prefix) { Object.keys(parts).forEach(k => { if (k.startsWith(prefix)) delete parts[k]; }); }

// ---------------------------------------------------------------- sidebar
function drawSide() {
  document.documentElement.dataset.theme = M.theme;
  const g = M.games.find(x => x.id === M.sel) || M.games[0];
  setAccent(document.documentElement, g.accent);
  $("#count").textContent = M.games.length;
  part($("#games"), {games: M.games, sel: M.sel, view}, d => d.games.map(x => `
    <div class="game-row ${x.id === d.sel && d.view === "game" ? "sel" : ""}" role="button" tabindex="0" data-game="${esc(x.id)}" style="--accent:${esc(x.accent)}">
      ${x.box ? `<div class="thumb"><img data-img="${esc(x.box)}" hidden alt=""></div>`
              : `<div class="thumb blank">${esc(x.title[0])}</div>`}
      <div><div class="t">${esc(x.title)}</div>
        <div class="s">${x.running ? `<span class="dot pos"></span>Running` : x.finished ? "Finished" : x.steps ? x.pct + "% of the walkthrough" : "Played " + esc(x.played)}</div></div>
    </div>`).join(""));
  const p = M.profile;
  part($("#add"), {view, id: addId, f: fetchLine()}, d => `<div class="link-row ${d.view === "add" && !d.id ? "sel" : ""}" role="button" tabindex="0" data-view="add">${icon("plus")}<span>Add a game</span></div>
    <div class="link-row ${d.view === "free" ? "sel" : ""}" role="button" tabindex="0" data-view="free">${icon("download")}<span>Free games</span>${d.f ? `<span class="badge">${esc(d.f)}</span>` : ""}</div>`);
  part($("#me"), {p, view}, d => `
    <div class="av" style="--frame:${esc(d.p.frame || "transparent")}"><img class="pix" data-img="${esc(d.p.avatar)}" hidden alt=""></div>
    <div><div class="t">Level ${d.p.level} · ${esc(d.p.title)}</div>
      <div class="s"><span class="num">${d.p.balance.toLocaleString("en")}</span> points to spend</div>
      <div class="bar"><i style="width:${Math.round(d.p.bar * 100)}%"></i></div></div>`);
  $("#me").classList.toggle("sel", view === "profile");
  part($("#links"), {view, upd: M.update}, d => [
    ["settings", "gear", "Settings"], ["ideas", "bulb", "Ideas"], ["news", "news", "What's new"],
    ["board", "board", "Leaderboard"], ["update", "download", "Updates"]].map(([k, ic, t]) => `
    <div class="link-row ${d.view === k ? "sel" : ""}" data-view="${k}">${icon(ic)}<span>${t}</span>
      ${k === "update" && d.upd ? `<span class="badge">${esc(d.upd)}</span>` : ""}</div>`).join(""));
  part($("#conn"), {c: M.conn, t: M.tone}, d => `<span class="dot ${d.t}"></span><span>${esc(d.c)}</span>`);
  $("#ver").textContent = "Version " + M.version;
}

// ---------------------------------------------------------------- the game page
function gameSkeleton() {
  $("#main").innerHTML = `
    <div id="g-hero"></div><div id="g-stats"></div><div id="g-msg"></div>
    <div class="g-body"><div class="g-main"><div id="g-tabs" class="tabs"></div><div id="g-tab"></div></div>
      <aside id="g-rail" class="rail"></aside></div>`;
  forget("g-");
}

function drawGame() {
  if (!$("#g-hero")) gameSkeleton();
  const P = M.page;
  setAccent($("#main"), P.accent);
  if (entered !== P.id) {                       // another game: its page comes in once
    entered = P.id;
    const el = $("#main");
    el.classList.remove("enter"); void el.offsetWidth; el.classList.add("enter");
    setTimeout(() => { if (entered === P.id) el.classList.remove("enter"); }, 1100);
  }
  part($("#g-hero"), {id: P.id, title: P.title, sub: P.sub, box: P.box, snap: P.snap, tp: P.titlepic, ban: P.banner,
                      run: P.running, ov: P.overlay, fin: P.finished, share: P.share, kind: P.kind, added: P.added, free: !!P.free, id2: P.id}, d => {
    const art = d.snap || d.tp;
    return `<div class="hero">
      ${art ? `<div class="hero-art ${d.free ? "" : "pix"}" data-img="${esc(art)}"></div>` : d.ban ? `<div class="hero-art map pix" data-img="${esc(d.ban)}" style="background-size:${8 * 16}px auto"></div>` : ""}
      <div class="hero-fade"></div>
      <div class="hero-in">
        ${d.box ? `<img class="box" data-img="${esc(d.box)}" hidden alt="">` : ""}
        <div class="hero-text">
          <div class="sub">${esc(d.sub)}</div>
          <h1>${esc(d.title)}</h1>
          <div class="actions">
            ${d.run ? `<button class="btn primary big" disabled><span class="running-dot"></span>Running</button>`
                    : `<button class="btn primary big" data-act="play">${icon("play")}Play</button>`}
            <button class="btn big" data-act="overlay">${icon("layers")}${d.ov ? "Close overlay" : "Overlay"}</button>
            ${d.free ? `<button class="btn big ghost" data-act="free-page">${icon("download")}Free games</button>`
              : d.added ? `<button class="btn big ghost" data-act="edit-game">${icon("gear")}Edit</button>`
                      : `<button class="btn big ghost" data-act="rom">${icon("folder")}${d.kind === "retroarch" ? "Choose ROM" : "Choose the game"}</button>`}
            ${d.share ? `<button class="btn big ghost" data-act="share">${icon("share")}Share</button>` : ""}
            ${d.fin ? `<span class="badge-done">${icon("trophyf")}${esc(d.fin)}</span>` : ""}
          </div>
        </div>
      </div></div>`;
  });
  part($("#g-stats"), {pr: P.progress, a: P.ach, pt: P.points, t: P.playtime, tn: P.time_notes, l: P.last, s: P.save, sn: P.save_notes}, d => `
    <div class="stats">
      ${d.pr[1] ? `<div class="stat"><div class="k">Walkthrough</div><div class="v num">${d.pr[0]} / ${d.pr[1]}</div>
        <div class="bar"><i style="width:${d.pr[1] ? Math.round(100 * d.pr[0] / d.pr[1]) : 0}%"></i></div></div>` : ""}
      ${d.a[1] ? `<div class="stat"><div class="k">Achievements</div><div class="v num">${d.a[0]} / ${d.a[1]}</div>
        <div class="n">${d.pt[0].toLocaleString("en")} of ${d.pt[1].toLocaleString("en")} points</div></div>` : ""}
      <div class="stat"><div class="k">Play time</div><div class="v">${esc(d.t)}</div><div class="n">${d.tn.map(esc).join("<br>")}</div></div>
      <div class="stat"><div class="k">Last played</div><div class="v">${esc(d.l)}</div></div>
      <div class="stat"><div class="k">Last save</div><div class="v">${esc(d.s)}</div><div class="n">${d.sn.map(esc).join("<br>")}</div></div>
    </div>`);
  part($("#g-msg"), {m: P.message, e: P.error}, d => d.m ? `<div class="msg ${d.e ? "err" : ""}"><span class="dot ${d.e ? "neg" : "pos"}"></span>${esc(d.m)}</div>` : "");
  const has = {walk: P.steps.length > 0, guides: !!P.guides, ach: P.ach[1] > 0, about: P.kind === "retroarch"};
  if (!has[tab]) tab = ["walk", "ach", "about"].find(k => has[k]) || tab;
  part($("#g-tabs"), {has, tab, n: P.steps.length, a: P.ach}, d => [["walk", "Walkthrough", d.n + " steps"], ["guides", "Guides", ""],
    ["ach", "Achievements", d.a[0] + " / " + d.a[1]], ["about", "About", ""]].filter(([k]) => d.has[k]).map(([k, t, s]) =>
    `<div class="tab ${d.tab === k ? "on" : ""}" data-tab="${k}">${t}${s ? `<small>${esc(s)}</small>` : ""}</div>`).join(""));
  $(".g-body").classList.toggle("full", tab === "guides" && has.guides);      // the tables take the whole width
  if (!has[tab]) part($("#g-tab"), {k: "none"}, () => `<p class="text2" style="max-width:620px">This game has no walkthrough or achievements here. Play starts it, and its play time is counted while it runs.</p>`);
  else if (tab === "walk") part($("#g-tab"), {k: "walk", s: P.steps, open: [...opened]}, drawSteps);
  else if (tab === "guides") drawGuides(P.id);
  else if (tab === "ach") part($("#g-tab"), {k: "ach", a: P.achs, n: P.ach, pts: P.points, pin: P.pin}, drawAchs);
  else part($("#g-tab"), {k: "about", a: P.about, note: P.moby_note, tp: P.titlepic, snap: P.snap}, drawAbout);
  part($("#g-rail"), {id: P.id, free: P.free, seen: P.seen, note: P.note, blurb: P.blurb, steps: P.steps.length, kind: P.kind, armed: resetArmed > Date.now()}, d => `
    ${d.kind !== "retroarch" && !d.seen ? "" : `<div class="card"><h3>Where you are</h3><p>${esc(d.seen || "Not seen in a game yet. Start the game and the companion follows along")}</p></div>`}
    ${d.blurb ? `<div class="card"><h3>${d.kind === "retroarch" ? "About this guide" : "About this game"}</h3><p>${esc(d.blurb)}</p></div>` : ""}
    ${!d.free ? "" : `<div class="card"><h3>Keys</h3><p>${esc(d.free.keys)}</p></div>
      <div class="card"><h3>A free game</h3><p>Licence: ${esc(d.free.licence)}${d.free.credit ? "<br>" + esc(d.free.credit) : ""}</p>
        <p style="margin-top:8px"><span class="lnk" data-open-url="free:${esc(d.id)}">Its own page</span></p></div>`}
    <div class="card"><h3>Your game file</h3><p class="path">${esc(d.note)}</p></div>
    ${!d.steps ? "" : `<div class="card"><h3>Walkthrough progress</h3>
      <p style="margin-bottom:10px">Steps are ticked off by themselves while you play. Resetting clears what is ticked here; achievements stay.</p>
      <button class="btn small ${d.armed ? "danger" : "ghost"}" data-act="reset">${d.armed ? "Click again to reset" : "Reset progress"}</button></div>`}`);
}

function drawSteps(d) {
  return d.s.map(s => {
    const open = s.cur || d.open.includes(s.i);
    return `${s.ch ? `<div class="ch">${esc(s.ch)}</div>` : ""}
      <div class="step ${s.done ? "done" : ""} ${s.cur ? "cur" : ""}" data-step="${s.i}">
        <div class="box2" data-tick="${s.i}" title="${s.done ? "Mark as not done" : "Mark as done"}">${s.done ? icon("check") : ""}</div>
        <div>${s.cur ? `<div class="here">You are here</div>` : ""}
          <div class="tt" data-open="${s.i}"><span class="num">${s.i + 1}</span>${esc(s.title)}</div>
          ${open && s.lines.length ? `<div class="lines">${s.lines.map(l => `<p>${esc(l)}</p>`).join("")}</div>` : ""}</div>
      </div>`;
  }).join("");
}

// The Guides tab: tables a plugin builds (companion/plugin.py, guides()), asked for each time the tab is opened.
let GD = null;                 // {id, guides, note} of the game shown, or {id} while they are on their way
const guideSel = {};          // game -> id of the table shown
let guideFind = "", guidePick = 0, guideSort = null;       // words to look for, column of "for whom", [column, downwards]

async function loadGuides(id) {
  GD = {id};
  const d = await api().guides(id);
  if (GD.id !== id) return;
  GD = d; guideFind = ""; guidePick = 0; guideSort = null;
  if (view === "game" && tab === "guides") { delete parts["g-tab"]; drawGame(); }
}
function guide() { return GD && GD.guides && (GD.guides.find(x => x.id === guideSel[GD.id]) || GD.guides[0]); }

function drawGuides(id) {
  if (!GD || GD.id !== id) loadGuides(id);
  const q = guide();
  part($("#g-tab"), {k: "guides", id, q: q && q.id, load: !q}, () => !q ? `<p class="muted">Putting the tables together</p>` : `
    <div class="gd-pick chips">${GD.guides.map(x => `<button class="chip-b ${x === q ? "on" : ""}" data-guide="${esc(x.id)}">${esc(x.title)}</button>`).join("")}</div>
    ${GD.note ? `<div class="msg"><span class="dot"></span>${esc(GD.note)}</div>` : ""}
    <div class="gd-head"><div><h2>${esc(q.title)}</h2><p>${esc(q.text || "")}</p></div>
      <input class="input" id="gd-find" placeholder="Find in this table" value="${esc(guideFind)}"></div>
    <div id="gd-for"></div><div id="gd-table"></div>`);
  if (q && !$("#gd-table").childNodes.length) drawTable();
}

function drawTable() {
  const q = guide(), words = guideFind.toLowerCase().split(/\s+/).filter(Boolean), el = $("#gd-table");
  if (!q || !el) return;
  $("#gd-for").innerHTML = !(q.pick || []).length ? "" : `<div class="chips gd-who"><button class="chip-b ${guidePick ? "" : "on"}" data-who="0">Everybody</button>${
    q.pick.map(k => `<button class="chip-b ${guidePick === k ? "on" : ""}" data-who="${k}">${esc(q.cols[k][0])}</button>`).join("")}</div>`;
  let rows = q.rows.filter(r => (!guidePick || r.c[guidePick]) &&
    (!words.length || (t => words.every(w => t.includes(w)))([r.g, ...r.c.filter(c => typeof c !== "boolean" && c !== null), ...r.n].join(" ").toLowerCase())));
  if (guideSort) {
    const [k, down] = guideSort, num = q.cols[k][1] === "num";
    const v = r => num ? (r.c[k] === null ? -Infinity : r.c[k]) : q.cols[k][1] === "yes" ? (r.c[k] ? 0 : 1) : String(r.c[k]);
    rows = [...rows].sort((a, b) => (x => down ? -x : x)(num || q.cols[k][1] === "yes" ? v(a) - v(b) || 0 : v(a).localeCompare(v(b))));
  }
  const cell = (c, [, kind]) => kind === "yes" ? `<td class="yes">${c === true ? icon("check") : c ? `<span class="hi">${esc(c)}</span>` : ""}</td>`
    : kind === "num" ? `<td class="num">${c === null ? "" : c.toLocaleString("en")}</td>` : `<td>${esc(c === null ? "" : c)}</td>`;
  let last = "";
  el.innerHTML = !rows.length ? `<p class="muted">Nothing in this table fits</p>` : `<table class="guide"><thead><tr>${q.cols.map(([t, kind], k) =>
    `<th class="${kind}" data-sort="${k}" aria-sort="${guideSort && guideSort[0] === k ? guideSort[1] ? "descending" : "ascending" : "none"}">${esc(t)}</th>`).join("")}</tr></thead><tbody>${
    rows.map(r => {
      const head = !guideSort && r.g !== last ? `<tr class="gd-grp"><td colspan="${q.cols.length}">${esc(r.g)}</td></tr>` : "";
      last = r.g;
      return `${head}<tr class="${r.n.length ? "has" : ""}">${r.c.map((c, i) => cell(c, q.cols[i])).join("")}</tr>${
        r.n.length ? `<tr class="gd-n"><td colspan="${q.cols.length}">${r.n.map(n => `<p>${esc(n)}</p>`).join("")}</td></tr>` : ""}`;
    }).join("")}</tbody></table>`;
}

function drawAchs(d) {
  let out = `<div class="ach-head"><span>${d.n[0]} of ${d.n[1]} earned · ${d.pts[0].toLocaleString("en")} of ${d.pts[1].toLocaleString("en")} points</span>
    <span>${d.pin ? "Pin earned ones to show them on your profile" : "Kept on this computer; a game you added does not count for your level"}</span></div>`;
  for (const a of d.a) {
    if (a.group !== null) out += `<div class="grp">${esc(a.group || "General")}<span>${a.got} of ${a.of}</span></div>`;
    const got = !!a.when;
    out += `<div class="ach ${got ? "got" : ""}" style="--g:var(--${a.grade})">
      <div class="ic">${icon(got ? "trophyf" : "trophy")}</div>
      <div><div class="tt">${esc(a.title)}</div><div class="tx">${esc(a.text)}</div>
        ${a.prog && a.prog[1] > 1 ? `<div class="bar"><i style="width:${Math.round(100 * a.prog[0] / a.prog[1])}%"></i></div>
          <div class="pr num">${a.prog[0].toLocaleString("en")} / ${a.prog[1].toLocaleString("en")}</div>` : ""}</div>
      <div class="rt"><span>${got ? esc(a.date) : esc(a.grade)}${a.rare ? " · " + esc(a.rare) : ""}</span>
        <span class="pts num">+${a.points}</span>
        ${!d.pin ? "" : got ? `<button class="ib pinb ${a.shown ? "on" : ""}" data-pin="${esc(a.id)}" title="${a.shown ? "Take it off your profile" : "Show it on your profile"}">${icon("star")}</button>` : `<span class="pinspace"></span>`}
      </div></div>`;
  }
  return out;
}

function drawAbout(d) {
  const pics = [[d.tp, "Title screen"], [d.snap, "In the game"]].filter(x => x[0]);
  let out = pics.length ? `<div class="gallery">${pics.map(([k, c]) =>
    `<figure><img class="pix" data-img="${esc(k)}" hidden alt=""><figcaption>${c}</figcaption></figure>`).join("")}</div>` : "";
  if (d.a) {
    out += `<dl class="facts">${d.a.facts.map(([k, v]) => `<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`).join("")}</dl>`;
    if (d.a.text) out += `<div class="prose">${esc(d.a.text)}</div>`;
    if (d.a.url) out += `<p style="margin-top:16px"><span class="lnk" data-open-url="moby">The game on MobyGames</span></p>`;
  } else out += `<p class="muted">${esc(d.note)}</p>`;
  if (pics.length) out += `<p class="muted" style="font-size:12px;margin-top:20px">Pictures: libretro-thumbnails, fetched when the game is first shown.</p>`;
  return out;
}

// ---------------------------------------------------------------- other pages
async function openView(v) {
  view = v;
  entered = null;
  forget("p-");
  drawSide();
  const main = $("#main");
  main.scrollTop = 0;
  if (v === "game") { gameSkeleton(); drawGame(); return; }
  main.innerHTML = `<div class="page" id="p-${v}"><p class="muted">Loading</p></div>`;
  if (v === "profile") drawProfile(await api().profile());
  else if (v === "add") drawAdd(await api().game_form(addId));
  else if (v === "free") { F = await api().free_games(); drawFree(); }
  else if (v === "settings") drawSettings(await api().settings());
  else if (v === "news") drawNews(await api().news());
  else if (v === "ideas") { const r = await api().ideas(); drawIdeas(null, r.signed_in); }
  else if (v === "board") { await api().board(); }
  else if (v === "update") drawUpdate(await api().update_page());
}
function pageEl(v) { return view === v ? $("#p-" + v) : null; }

function drawProfile(p) {
  const el = pageEl("profile");
  if (!el) return;
  let shop = "", last = null;
  for (const it of p.shop) {
    if (it.head !== last) { shop += `${last ? "</div>" : ""}<div class="shop-g"><h3>${esc(it.head)}</h3>`; last = it.head; }
    let act;
    if (!it.owns) act = it.why ? `<span class="price">${esc(it.why)}</span>`
      : `<span class="price num">${it.price.toLocaleString("en")} points</span><button class="btn small" data-shop="${esc(it.id)}" data-what="buy">Buy</button>`;
    else if (it.used) act = `<span class="used">In use</span>` + (it.one_of ? "" : `<button class="btn small ghost" data-shop="${esc(it.id)}" data-what="off">Turn off</button>`);
    else act = `<button class="btn small" data-shop="${esc(it.id)}" data-what="use">Use</button>`;
    if (it.kind === "chime") act = `<button class="btn small ghost" data-chime="${esc(it.id)}">${icon("sound")}Listen</button>` + act;
    shop += `<div class="item"><div><div class="t">${esc(it.title)}</div><div class="s">${esc(it.text)}</div></div><div class="row">${act}</div></div>`;
  }
  shop += last ? "</div>" : "";
  const acct = p.signed_in ? `
      <p class="text2" style="margin:0 0 4px">Signed in as <b style="font-weight:500">${esc(p.name)}</b> · ${esc(p.email)}</p>
      <p class="muted" style="margin:0 0 14px;font-size:13px">${esc(p.acct_line)}</p>
      <label class="check"><input type="checkbox" id="pub" ${p.page ? "checked" : ""}><span>Public profile page
        <small>${p.page ? `Anyone with the address sees your level, trophies and showcase: <span class="lnk" data-open-url="public">${esc(p.page_short)}</span>` : "Off: nobody can look up your profile"}</small></span></label>
      <div class="row" style="margin-top:12px"><button class="btn small" data-act="sync">${icon("refresh")}Sync now</button>
        <button class="btn small ghost" data-act="signout">Sign out</button>
        <button class="btn small ghost danger" data-form="delete">Delete account</button></div>`
    : `<p class="text2" style="margin:0 0 14px;max-width:620px">With a free account your trophies are kept on the server, follow you to other computers and count on the leaderboard. Without one everything stays on this computer.</p>
      <div class="row"><button class="btn small" data-form="login">Sign in</button><button class="btn small ghost" data-form="create">Create account</button>
        <span class="lnk" style="font-size:13px;margin-left:8px" data-form="forgot">Forgot the password</span></div>`;
  const bg = p.bg || "";
  el.innerHTML = `
    <div class="pf-top">${bg ? (bg.startsWith("css:") ? `<div class="pf-bg ${esc(bg.slice(4))}"></div>`
      : `<div class="pf-bg pix" data-img="${esc(bg)}"></div>`) + `<div class="pf-fade"></div>` : ""}
    <div class="pf-head">
      <div class="av" style="--frame:${esc(p.frame || "transparent")}"><img class="pix" data-img="${esc(p.avatar)}" hidden alt=""></div>
      <div><h1>Level ${p.level} · ${esc(p.title)}</h1>
        <div class="muted" style="margin:4px 0 10px">${esc(p.trophies)}</div>
        <div class="row"><button class="btn small" data-act="avatar">Change picture</button></div></div>
    </div></div>
    <div style="max-width:520px;margin-top:20px"><div class="bar"><i style="width:${Math.round(p.bar * 100)}%"></i></div>
      <div class="muted" style="font-size:12px;margin-top:6px">${esc(p.next)}</div></div>
    <div class="figs"><div><div class="k">Earned</div><div class="v num">${p.earned.toLocaleString("en")}</div></div>
      <div><div class="k">Spent</div><div class="v num">${p.spent.toLocaleString("en")}</div></div>
      <div><div class="k">To spend</div><div class="v num">${p.balance.toLocaleString("en")}</div></div>
      <div><div class="k">Play time, all games</div><div class="v">${esc(M.profile.playtime)}</div></div></div>
    <h2>Showcase<small>${p.showcase.length} of ${p.showcase_max}</small></h2>
    ${p.showcase.length ? `<div class="show-row">${p.showcase.map(s => `<span class="chip" style="--g:var(--${s.grade})">${icon("trophyf")}${esc(s.title)}</span>`).join("")}</div>`
      : `<p class="muted" style="margin:0">Pin earned achievements with the star in a game's Achievements tab.</p>`}
    <h2>Milestones</h2>
    <div class="miles">${p.milestones.map(m => `<div class="mile ${m.have >= m.need ? "got" : ""}"><div class="t">${esc(m.title)}</div>
      <div class="s">${esc(m.text)}</div><div class="bar"><i style="width:${Math.round(100 * m.have / m.need)}%"></i></div></div>`).join("")}</div>
    <h2>Account</h2>${acct}
    <h2>Shop<small>points buy looks and extras; nothing here is needed to play</small></h2>${shop}`;
  fillImages(el);
  const pub = $("#pub", el);
  if (pub) pub.onchange = () => api().set_public(pub.checked);
}

function drawSettings(s) {
  const el = pageEl("settings");
  if (!el) return;
  el.innerHTML = `<h1>Settings</h1><p class="lead">Saved when you press Save.</p>
    <div class="form-grid">
      <div class="field"><span>RetroArch program</span>
        <div class="row" style="flex-wrap:nowrap"><input class="input" id="s-ra" style="flex:1" value="${esc(s.retroarch)}">
          <button class="btn" data-act="browse-ra">Browse</button><button class="btn ghost" data-act="detect-ra">Detect</button></div>
        <pre class="info" id="s-check" style="${s.check.error ? "color:var(--neg)" : ""}">${esc(s.check.text)}</pre></div>
      <div><div class="field"><span>Where the game and the overlay go when you press Play</span></div>
        ${s.layouts.map(([k, t]) => `<label class="radio"><input type="radio" name="lay" value="${k}" ${s.layout === k ? "checked" : ""}>
          <span>${{docked: "Beside the game", window: "Over the game", fullscreen: "As RetroArch is set up"}[k]}<small>${esc(t)}</small></span></label>`).join("")}</div>
      <div>
        ${[["auto_overlay", "Open the overlay by itself", "When a game with a plugin is running in RetroArch"],
           ["ra_msg", "Announce achievements inside RetroArch too", "A short message at the bottom of the game picture"],
           ["ra_shot", "Take a screenshot on every achievement", "Saved where RetroArch keeps its screenshots"],
           ["covers", "Fetch box art and pictures of the games", "From libretro-thumbnails on GitHub, once per game"],
           ["update_check", "Look for a new version at start", "Asks GitHub for the latest release; nothing is installed without you"],
           ["discord", "Show the game on Discord", "Rich Presence: the game and the step you are on, while Discord runs"]].map(([k, t, n]) =>
          `<label class="check"><input type="checkbox" id="s-${k}" ${s[k] ? "checked" : ""}><span>${t}<small>${n}</small></span></label>`).join("")}
      </div>
      ${s.need_discord_app ? `<div class="field"><span>Discord application ID (for Rich Presence)</span><input class="input" id="s-discord_app" value="${esc(s.discord_app)}"></div>` : ""}
      <div class="field"><span>MobyGames API key (your own, from mobygames.com; fills the About tab)</span><input class="input mono" id="s-moby" value="${esc(s.moby_key)}"></div>
      <div class="field"><span>Your own plugins</span><p class="text2" style="margin:0;font-size:13px">Python files in <span class="mono selectable">${esc(s.user_dir)}</span> are loaded at start.</p>
        ${s.plugin_errors.length ? `<pre class="info" style="color:var(--neg)">${esc(s.plugin_errors.join("\n"))}</pre>` : ""}</div>
      <div class="row"><button class="btn primary" data-act="save-settings">Save</button><span class="muted" id="s-msg" style="font-size:13px"></span></div>
    </div>`;
  const ra = $("#s-ra", el);
  let t = 0;
  ra.oninput = () => { clearTimeout(t); t = setTimeout(async () => showCheck(await api().check_ra(ra.value)), 300); };
}
function showCheck(c) { const el = $("#s-check"); if (el) { el.textContent = c.text; el.style.color = c.error ? "var(--neg)" : ""; } }

// ---- the free games: fetching and deleting them
let F = null, freeGroup = "", freeFind = "";
const fetching = () => Object.entries((M && M.fetch) || {}).filter(([, j]) => j.state !== "failed");
function fetchLine() {
  const f = fetching(), now = f.find(([, j]) => j.state !== "waiting");
  return !now ? "" : now[1].state === "unpacking" ? "Unpacking" : now[1].pct + "%" + (f.length > 1 ? " +" + (f.length - 1) : "");
}
function drawFree() {
  const el = pageEl("free");
  if (!el || !F) return;
  if (!$("#f-list", el)) {
    el.classList.add("wide");
    el.innerHTML = `<h1>Free games</h1>
      <p class="lead">Games whose owners give them away, or whose licence lets anyone have them. Installing fetches one from its maker's own address; deleting it gives the room back and keeps your saves.</p>
      <div class="f-bar"><div id="f-groups" class="chips"></div><input class="input" id="f-find" placeholder="Search" aria-label="Search" value="${esc(freeFind)}"></div>
      <div id="f-list" class="f-list"></div><p class="muted" id="f-room" style="font-size:12px;margin-top:24px"></p>`;
    $("#f-find", el).oninput = e => { freeFind = e.target.value; drawFree(); };
  }
  const names = [...new Set(F.games.map(g => g.group))], have = F.games.filter(g => g.state === "here" || g.state === "newer").length;
  part($("#f-groups"), {names, freeGroup, have, n: F.games.length}, d => [["", "All", d.n], ["+", "Installed", d.have], ...d.names.map(n => [n, n, 0])].map(([k, t, n]) =>
    `<button class="chip-b ${d.freeGroup === k ? "on" : ""}" aria-pressed="${d.freeGroup === k}" data-group="${esc(k)}">${esc(t)}${n || k === "+" ? `<small>${n}</small>` : ""}</button>`).join(""));
  const find = freeFind.trim().toLowerCase();
  const list = F.games.map(g => ({...g, job: M.fetch[g.id] || null})).filter(g => (!freeGroup || (freeGroup === "+" ? g.state === "here" || g.state === "newer" || g.job : g.group === freeGroup))
    && (!find || (g.title + " " + g.publisher + " " + g.year + " " + g.blurb).toLowerCase().includes(find)));
  // cards stay in place while a download moves: only what changed is drawn again
  const box = $("#f-list"), ids = list.map(g => g.id).join();
  if (box.dataset.ids !== ids) {
    box.dataset.ids = ids; forget("fc-");
    box.innerHTML = list.map(g => `<article class="f-card" id="fc-${esc(g.id)}"></article>`).join("") || `<p class="muted">Nothing here${find ? " with that name" : " yet"}</p>`;
  }
  for (const g of list) part($("#fc-" + g.id), {g, armed: freeArmed === g.id}, freeCard);
  $("#f-room").textContent = `${F.used ? "The free games take up " + F.used + ". " : ""}${F.free} free on the disk. They are kept in ${F.folder}`;
}
let freeArmed = "";
function freeCard({g, armed}) {
  const j = g.job, failed = j && j.state === "failed", busy = j && !failed, here = g.state === "here" || g.state === "newer";
  const b = (act, text, cls) => `<button class="btn small ${cls || ""}" data-free="${act}" data-id="${esc(g.id)}">${text}</button>`;
  return `<div class="f-pic" style="--accent:${esc(g.accent || "#9a86d8")}">${g.pic ? `<img src="${esc(g.pic)}" loading="lazy" alt="">` : `<span>${esc(g.title)}</span>`}</div>
    <div class="f-in"><h3>${esc(g.title)}</h3><div class="by">${esc([g.year, g.publisher].filter(Boolean).join(" · "))}</div>
      <p>${esc(g.blurb)}</p>
      ${failed ? `<p class="neg f-err">${esc(j.error)}</p>` : ""}
      ${busy ? `<div class="bar"><i style="width:${j.state === "unpacking" ? 100 : j.pct}%"></i></div>` : ""}
      <div class="f-foot">${busy ? `<span>${j.state === "waiting" ? "Waiting" : j.state === "unpacking" ? "Unpacking" : j.pct + "% of " + esc(g.get)}</span>${b("stop", "Cancel", "ghost")}`
        : here ? `<span>${g.state === "newer" ? "A newer version is here" : "Installed, " + esc(g.disk)}</span>${b("drop", armed ? "Click again to delete" : "Delete", "ghost" + (armed ? " danger" : ""))}${g.state === "newer" ? b("get", "Update") : ""}${b("play", "Play", "primary")}`
        : `<span title="${esc(g.licence)}">${esc(g.get)}${g.engine ? `, with ${esc(g.engine)}` : ""}<br>${esc(g.licence)}</span>${b("get", failed ? "Try again" : "Install")}`}</div></div>`;
}
async function freeAct(act, id) {
  const g = F.games.find(x => x.id === id);
  let err = "";
  if (act === "get" && g.accept && g.state !== "newer") {      // its page asks for this before every download
    dialog(`<h2>${esc(g.title)}</h2><p class="note">${esc(g.accept)}</p><p class="note">By installing it you confirm that these files are for non-commercial use only. <span class="lnk" data-open-url="free:${esc(id)}">The page of mamedev.org</span></p>
      <div class="foot"><span class="m"></span><button class="btn ghost" data-act="close-dlg">Cancel</button><button class="btn primary" data-free="agree" data-id="${esc(id)}">Agree and install</button></div>`);
    return;
  }
  if (act === "agree") { closeDialog(); act = "get"; }
  if (act === "get") err = await api().free_get(id);
  else if (act === "stop") await api().free_stop(id);
  else if (act === "drop") {
    if (freeArmed !== id) { freeArmed = id; setTimeout(() => { if (freeArmed === id) { freeArmed = ""; drawFree(); } }, 4000); return drawFree(); }
    freeArmed = "";
    err = await api().free_delete(id);
  } else if (act === "play") { await api().select(id); opened.clear(); await openView("game"); return api().play(); }
  await freshFree(err && [id, err]);
}
async function freshFree(err) {
  F = await api().free_games();
  drawFree();
  if (err) { const c = $("#fc-" + err[0] + " .f-foot"); if (c) c.insertAdjacentHTML("beforebegin", `<p class="neg f-err">${esc(err[1])}</p>`); }
}

// ---- add a game, or change one that was added
let addId = null, G = null;
const KIND = {
  exe: ["A program", "The game is a Windows program of its own", "The game's program"],
  program: ["A file for another program", "An interpreter or an emulator opens the game's file. For ScummVM choose any file in the game's folder, for DOSBox the game's .exe, .com or .bat", "The game's file"],
  web: ["A page", "A game or an emulator that runs in a browser: a file on this computer or an https address", "The page, or its https address"],
};
function drawAdd(f) {
  const el = pageEl("add");
  if (!el) return;
  G = f;
  const pick = (id, what, value, note) => `<div class="row" style="flex-wrap:nowrap"><input class="input" id="a-${id}" style="flex:1" value="${esc(value)}">
    <button class="btn" data-pick="${id}" data-what="${what}">Browse</button></div>${note ? `<small class="muted">${note}</small>` : ""}`;
  el.innerHTML = `<h1>${f.id ? "Change " + esc(f.title) : "Add a game"}</h1>
    <p class="lead">Any game on this computer can stand in the library. Play starts it and its play time is counted. A game made with the developer kit also brings its achievements and its own overlay.</p>
    <div class="form-grid">
      <div>${Object.entries(KIND).map(([k, [t, n]]) => `<label class="radio"><input type="radio" name="kind" value="${k}" ${f.kind === k ? "checked" : ""}>
        <span>${t}<small>${n}</small></span></label>`).join("")}</div>
      <div class="field"><span>${KIND[f.kind][2]}</span>${pick("file", "file", f.file)}</div>
      ${f.kind === "program" ? `<div class="field"><span>The program that opens it</span>${pick("program", "program", f.program)}</div>` : ""}
      ${f.kind === "web" ? "" : `<div class="field"><span>What the program is started with</span><input class="input mono" id="a-args" value="${esc(f.args)}">
        <small class="muted">${f.kind === "program" ? "{file} is the game's file, {folder} its folder. Left empty, the companion uses what the program is known to need" : "Usually nothing"}</small></div>`}
      <div class="field"><span>Title</span><input class="input" id="a-title" maxlength="80" value="${esc(f.title)}"></div>
      <div class="row" style="flex-wrap:nowrap;align-items:flex-start"><div class="field" style="flex:1"><span>Made or published by (optional)</span><input class="input" id="a-publisher" maxlength="80" value="${esc(f.publisher)}"></div>
        <div class="field" style="width:120px"><span>Year (optional)</span><input class="input" id="a-year" maxlength="4" value="${esc(f.year)}"></div></div>
      <div class="field"><span>Picture (optional)</span>${pick("picture", "picture", f.picture, "PNG, JPG or WebP, best in the shape of a box: 3 wide, 4 tall")}</div>
      ${f.described ? `<p class="text2" style="margin:0;font-size:13px">This game comes with a description of its own (retrocompanion.json): its achievements and steps are taken from there.</p>` : ""}
      ${f.notes.length ? `<pre class="info" style="color:var(--neg)">${esc(f.notes.join("\n"))}</pre>` : ""}
      <div class="row"><button class="btn primary" data-act="save-game">${f.id ? "Save" : "Add to the library"}</button>
        ${f.id ? `<button class="btn ghost danger" data-act="remove-game" id="a-remove">Remove from the library</button>` : ""}
        <span class="neg" id="a-msg" style="font-size:13px"></span></div>
    </div>`;
  el.querySelectorAll("input[name=kind]").forEach(r => { r.onchange = () => drawAdd({...readAdd(), kind: r.value, args: ""}); });
  $("#a-file", el).onchange = () => gameFile($("#a-file").value.trim());
}
function readAdd() {
  const v = (k, old) => { const e = $("#a-" + k); return e ? e.value.trim() : old || ""; };
  const f = {...G};
  for (const k of ["file", "program", "args", "title", "publisher", "year", "picture"]) f[k] = v(k, f[k]);
  return f;
}
async function gameFile(path) {                 // a file was chosen: its folder may say what the game is
  const f = readAdd(), got = await api().game_form(null, f.kind, path);
  if (got.described) return drawAdd({...f, ...got, id: f.id, program: f.program, args: f.args, picture: f.picture});
  drawAdd({...f, file: path, title: f.title || got.title, notes: got.notes, described: false});
}
async function pickFile(id, what) {
  const p = await api().browse_game(what, G.kind);
  if (!p) return;
  if (id === "file") return gameFile(p);
  const f = readAdd();
  f[id] = p;
  if (id === "program" && !f.args) f.args = await api().program_args(p);
  drawAdd(f);
}

function drawNews(news) {
  const el = pageEl("news");
  if (!el) return;
  el.innerHTML = `<h1>What's new</h1><p class="lead">What each version brought.</p>` + news.map(n => `
    <div class="news-e"><div class="d">${esc(n.date)}</div><div class="t">${esc(n.title)}</div>
      <ul>${n.items.map(i => `<li>${esc(i)}</li>`).join("")}</ul></div>`).join("");
}

let ideasSignedIn = false;
function drawIdeas(res, signedIn) {
  if (signedIn !== undefined) ideasSignedIn = signedIn;
  const el = pageEl("ideas");
  if (!el) return;
  const head = `<h1>Ideas</h1><p class="lead">Suggest what the companion should do next and vote for what you want most. The ones with the most votes are built first.</p>
    <div class="card" style="max-width:680px"><h3>Suggest an idea</h3>
      <div class="form-grid"><input class="input" id="i-title" placeholder="A short title" maxlength="80">
        <textarea class="input" id="i-text" rows="3" placeholder="What it would do, and why it would help (optional)" maxlength="1000"></textarea>
        <div class="row"><button class="btn" data-act="send-idea">Send</button><span class="muted" id="i-msg" style="font-size:13px">${ideasSignedIn ? "" : "Suggesting and voting need a free account"}</span></div></div></div>`;
  let body = `<p class="muted" style="margin-top:24px">Loading the ideas</p>`;
  if (res && res.error) body = `<p class="neg" style="margin-top:24px">${esc(res.error)}</p>`;
  else if (res) {
    const ideas = res.ideas;
    const groups = [["Your ideas", "Waiting for review, or not taken up", ideas.filter(i => i.status === "new" || i.status === "declined")],
      ["Planned", "Decided: these get built", ideas.filter(i => i.status === "planned")],
      ["Open for votes", "The most wanted ones are built first", ideas.filter(i => i.status === "open")],
      ["Done", "Suggested here and now in the program", ideas.filter(i => i.status === "done")]];
    body = groups.filter(g => g[2].length).map(([t, s, list]) => `<h2>${t}<small>${s}</small></h2>` + list.map(i => `
      <div class="idea"><div class="votes"><div class="n num ${i.voted ? "mine" : ""}">${i.votes}</div>
        ${i.status === "open" || i.status === "planned" ? `<button class="btn small ghost" data-vote="${i.id}">${i.voted ? "Unvote" : "Vote"}</button>` : ""}</div>
        <div><div class="t">${esc(i.title)}</div>${i.text ? `<div class="x">${esc(i.text)}</div>` : ""}
          ${i.reply ? `<div class="x"><b style="font-weight:500">Answer:</b> ${esc(i.reply)}</div>` : ""}
          <div class="m">Suggested by ${esc(i.name)} · ${new Date(i.created * 1000).toLocaleDateString("en-GB", {day: "numeric", month: "short", year: "numeric"})}${
            {new: " · waiting for review, only you see it", declined: " · not taken up"}[i.status] || ""}</div></div></div>`).join("")).join("");
  }
  const keep = el.querySelector("#i-title") ? [$("#i-title").value, $("#i-text").value, $("#i-msg").outerHTML] : null;
  el.innerHTML = head + `<div id="i-list">${body}</div>`;
  if (keep) { $("#i-title").value = keep[0]; $("#i-text").value = keep[1]; $("#i-msg").outerHTML = keep[2]; }
}

function drawBoard(res) {
  const el = pageEl("board");
  if (!el) return;
  if (res.error) { el.innerHTML = `<h1>Leaderboard</h1><p class="neg">${esc(res.error)}</p>`; return; }
  const me = res.me;
  el.innerHTML = `<h1>Leaderboard</h1><p class="lead">${res.total} ${res.total === 1 ? "player" : "players"} with trophies. Points come from achievements; the server counts them from what each player has unlocked.</p>
    <table class="board">${res.players.map(p => {
      const tr = p.trophies || {};
      const t = ["platinum", "gold", "silver", "bronze"].filter(g => tr[g]).map(g => tr[g] + " " + g).join(" · ") || "no trophies";
      const mine = me && p.name === me[0] && p.rank === me[1];
      return `<tr class="${mine ? "me" : ""}"><td class="r num">${p.rank}</td><td>${esc(p.name)}<div class="s">Level ${p.level || 1} · ${esc(p.title || "")} · ${esc(t)}</div></td>
        <td class="p num">${(p.points || 0).toLocaleString("en")}</td></tr>`;
    }).join("")}</table>`;
}

function drawUpdate(u) {
  const el = pageEl("update");
  if (!el) return;
  el.innerHTML = `<h1>Updates</h1><p class="lead">You have version ${esc(M.version)}.</p>
    <div class="card" style="max-width:680px"><h3 class="${u.error ? "neg" : ""}" style="font-size:15px;color:var(--text)">${esc(u.head)}</h3>
      ${u.note ? `<p style="margin-bottom:14px">${esc(u.note)}</p>` : ""}
      <div class="row">${u.can ? `<button class="btn primary" data-act="install">${icon("download")}Update now</button>` : ""}
        <button class="btn ghost" data-act="check-update" ${u.busy ? "disabled" : ""}>${icon("refresh")}Look again</button>
        ${u.release ? `<span class="lnk" style="font-size:13px" data-open-url="release">Release page</span>` : ""}</div></div>
    <h2>${u.release ? "In this version" : "Recent changes"}</h2><pre class="info" style="font-size:13px;color:var(--text2)">${esc(u.notes)}</pre>`;
}

// ---------------------------------------------------------------- dialogs
function dialog(html, wide) {
  $("#dlg").className = "dlg" + (wide ? " wide" : "");
  $("#dlg").innerHTML = html;
  $("#scrim").hidden = false;
  fillImages($("#dlg"));
}
function closeDialog() { $("#scrim").hidden = true; $("#dlg").innerHTML = ""; form = null; }

const FORMS = {
  login: ["Sign in", [["email", "Email address"], ["password", "Password"]], "Sign in", ""],
  create: ["Create account", [["name", "Player name, shown on the leaderboard"], ["email", "Email address"], ["password", "Password, at least 8 characters"]],
    "Create account", "Your email address is used only to sign in and to reset your password. Your player name, points and trophies appear on the public leaderboard. You can delete the account at any time. Details: retro.dieergames.hu/privacy"],
  forgot: ["Forgot the password", [["email", "Email address"]], "Send code", "A six-digit code is sent to this address, if it has an account"],
  code: ["Choose a new password", [["code", "Code from the email"], ["password", "New password, at least 8 characters"]], "Set password", "The code was sent to %s and works for 30 minutes"],
  delete: ["Delete account", [["password", "Password"]], "Delete account", "This removes the account and everything stored for it on the server. What is on this computer stays"],
};
function openForm(mode, email) {
  const [title, fields, action, note] = FORMS[mode];
  form = {mode, email: email || ""};
  dialog(`<h2>${title}</h2>${note ? `<p class="note">${esc(note.replace("%s", email || ""))}</p>` : ""}
    <div class="form-grid">${fields.map(([k, t]) => `<label class="field"><span>${t}</span>
      <input class="input" data-f="${k}" type="${k === "password" ? "password" : k === "email" ? "email" : "text"}" value="${k === "email" ? esc(email || "") : ""}"></label>`).join("")}</div>
    <div class="foot"><span class="m" id="f-msg"></span><button class="btn ghost" data-act="close-dlg">Cancel</button>
      <button class="btn ${mode === "delete" ? "danger" : "primary"}" data-act="send-form">${action}</button></div>`);
  const first = $("#dlg input");
  if (first) first.focus();
}
function sendForm() {
  const f = {};
  $("#dlg").querySelectorAll("[data-f]").forEach(i => (f[i.dataset.f] = i.value));
  if (form.mode === "code") f.email = form.email;
  $("#f-msg").className = "m"; $("#f-msg").textContent = "Working";
  api().account(form.mode, f);
}

function groups(items) {               // [[group name, [items]]] in the order the game gives them
  const out = [];
  for (const x of items) {
    const last = out[out.length - 1], g = x.group || "";
    if (last && last[0] === g) last[1].push(x); else out.push([g, [x]]);
  }
  return out;
}

async function openAvatars() {
  const a = await api().avatars();
  const btn = x => `<button class="${x.cur ? "cur" : ""} ${x.locked ? "locked" : ""}" data-av='${esc(JSON.stringify(x.set))}' title="${esc(x.name + (x.how ? " · " + x.how : ""))}" ${x.locked ? "data-locked='1'" : ""}>
    <img class="pix" data-img="${esc(x.key)}" hidden alt="">${x.locked ? icon("lock") : ""}</button>`;
  dialog(`<h2>Profile picture</h2><p class="note">Shown on your profile and the share picture. It stays on this computer.</p>
    <div class="field"><span>Portraits</span></div><div class="avs">${a.built.map(btn).join("")}</div>
    ${a.games.map(g => `<div class="field"><span>${esc(g.title)}</span></div><p class="note" style="margin:2px 0 0">${esc(g.note)}</p>
      ${groups(g.items).map(([name, list]) => (name ? `<p class="avg">${esc(name)}<span>${list.filter(x => !x.locked).length} of ${list.length}</span></p>` : "")
        + `<div class="avs">${list.map(btn).join("")}</div>`).join("")}`).join("")}
    <div class="foot"><span class="m" id="av-msg"></span><button class="btn ghost" data-act="save-avatar">${icon("download")}Save picture</button>
      <button class="btn ghost" data-act="own-avatar">${icon("folder")}Your own picture</button>
      <button class="btn" data-act="close-dlg">Done</button></div>`, true);
}

async function openShare() {
  dialog(`<h2>Share</h2><p class="note">A picture of your progress in this game. Nothing is sent anywhere: copy it or save it, then post it where you like.</p><p class="muted">Drawing</p>`, true);
  const r = await api().share();
  if (r.error) { $("#dlg").innerHTML = `<h2>Share</h2><p class="neg">${esc(r.error)}</p><div class="foot"><button class="btn" data-act="close-dlg">Close</button></div>`; return; }
  $("#dlg").innerHTML = `<h2>Share</h2><p class="note">A picture of your progress in this game. Nothing is sent anywhere: copy it or save it, then post it where you like.</p>
    <img class="share-img" src="${r.img}" alt="">
    <div class="foot"><span class="m" id="sh-msg"></span><button class="btn ghost" data-act="close-dlg">Close</button>
      <button class="btn" data-act="share-save">${icon("download")}Save as PNG</button><button class="btn primary" data-act="share-copy">${icon("copy")}Copy</button></div>`;
}

// ---------------------------------------------------------------- clicks
document.addEventListener("click", async ev => {
  const t = ev.target.closest("[data-free],[data-group],[data-pick],[data-game],[data-view],[data-act],[data-tab],[data-tick],[data-open],[data-pin],[data-shop],[data-chime],[data-form],[data-av],[data-vote],[data-open-url],[data-guide],[data-who],[data-sort],#me");
  if (!t) { if (ev.target.id === "scrim") closeDialog(); return; }
  const d = t.dataset;
  if (t.id === "me") return openView("profile");
  if (d.game) { opened.clear(); $("#main").scrollTop = 0; await api().select(d.game); if (view !== "game") openView("game"); return; }
  if (d.free) return freeAct(d.free, d.id);
  if ("group" in d) { freeGroup = d.group; return drawFree(); }
  if (d.pick) return pickFile(d.pick, d.what);
  if (d.view) { addId = null; freeFind = ""; return openView(d.view); }
  if (d.guide) { guideSel[GD.id] = d.guide; guideFind = ""; guidePick = 0; guideSort = null; return drawGuides(GD.id); }
  if (d.who) { guidePick = +d.who; return drawTable(); }
  if (d.sort) {                                    // first click: figures from the highest, words from A; then turned; then as it was
    const k = +d.sort, first = guide().cols[k][1] === "num", on = guideSort && guideSort[0] === k;
    guideSort = !on ? [k, first] : guideSort[1] === first ? [k, !first] : null;
    return drawTable();
  }
  if (d.tab) { if (d.tab === "guides") GD = null; tab = d.tab; api().tab(tab); drawGame(); return; }
  if (d.tick) { ev.stopPropagation(); return api().toggle_step(+d.tick); }
  if (d.open) { const i = +d.open; opened.has(i) ? opened.delete(i) : opened.add(i); return drawGame(); }
  if (d.pin) return api().toggle_show(d.pin);
  if (d.shop) return drawProfile(await api().shop(d.shop, d.what));
  if (d.chime) return api().chime(d.chime);
  if (d.form) return openForm(d.form);
  if (d.vote) { const m = await api().vote_idea(+d.vote); if (m) { const e = $("#i-msg"); if (e) { e.textContent = m; e.className = "neg"; } } return; }
  if (d.openUrl) return api().open(d.openUrl);
  if (d.av) {
    if (d.locked) { $("#av-msg").textContent = t.title; return; }
    const err = await api().set_avatar(JSON.parse(d.av));
    if (err) { $("#av-msg").textContent = err; return; }
    $("#dlg").querySelectorAll(".avs button").forEach(b => b.classList.toggle("cur", b === t));
    if (view === "profile") drawProfile(await api().profile());
    return;
  }
  switch (d.act) {
    case "play": {
      const r = await api().play();
      if (r === "rom") await api().choose_rom(true);
      else if (r === "settings") openView("settings");
      else if (r === "edit") { addId = M.sel; openView("add"); }
      return;
    }
    case "free-page": freeGroup = ""; freeFind = M.page.title; return openView("free");
    case "edit-game": addId = M.sel; return openView("add");
    case "save-game": {
      const err = await api().save_game(readAdd());
      if (err) { $("#a-msg").textContent = err; return; }
      return openView("game");
    }
    case "remove-game": {
      const b = $("#a-remove");
      if (!b.dataset.armed) { b.dataset.armed = 1; b.textContent = "Click again to remove"; $("#a-msg").textContent = ""; return; }
      const err = await api().remove_game(G.id);
      if (err) { $("#a-msg").textContent = err; return; }
      return openView("game");
    }
    case "rom": return api().choose_rom(false);
    case "overlay": return api().toggle_overlay();
    case "share": return openShare();
    case "share-copy": { const ok = await api().share_copy(); $("#sh-msg").textContent = ok ? "Copied: paste it anywhere" : "Could not copy it"; return; }
    case "share-save": { const r = await api().share_save(); if (r) { $("#sh-msg").textContent = r.replace(/^!/, ""); $("#sh-msg").className = "m" + (r[0] === "!" ? " err" : ""); } return; }
    case "reset":
      if (resetArmed > Date.now()) { resetArmed = 0; await api().reset_progress(); }
      else { resetArmed = Date.now() + 4000; setTimeout(() => { delete parts["g-rail"]; if (view === "game") drawGame(); }, 4100); }
      delete parts["g-rail"]; drawGame(); return;
    case "avatar": return openAvatars();
    case "own-avatar": { const err = await api().own_avatar(); if (err) $("#av-msg").textContent = err; else { closeDialog(); if (view === "profile") drawProfile(await api().profile()); } return; }
    case "save-avatar": { const r = await api().save_avatar(); if (r) $("#av-msg").textContent = r; return; }
    case "close-dlg": return closeDialog();
    case "send-form": return sendForm();
    case "sync": api().sync(); return;
    case "signout": await api().sign_out(); return drawProfile(await api().profile());
    case "browse-ra": { const p = await api().browse_ra(); if (p) { $("#s-ra").value = p; showCheck(await api().check_ra(p)); } return; }
    case "detect-ra": { const p = await api().detect_ra(); const m = $("#s-msg"); if (p) { $("#s-ra").value = p; showCheck(await api().check_ra(p)); m.textContent = "Found"; } else m.textContent = "RetroArch was not found in the usual places"; return; }
    case "save-settings": {
      const v = id => $("#s-" + id), c = id => !!(v(id) && v(id).checked);
      const lay = document.querySelector("input[name=lay]:checked");
      await api().settings_save({retroarch: v("ra").value, moby_key: v("moby").value, discord_app: v("discord_app") ? v("discord_app").value : "",
        layout: lay ? lay.value : "docked", auto_overlay: c("auto_overlay"), ra_msg: c("ra_msg"), ra_shot: c("ra_shot"),
        covers: c("covers"), update_check: c("update_check"), discord: c("discord")});
      $("#s-msg").textContent = "Saved";
      return;
    }
    case "send-idea": {
      const m = await api().send_idea($("#i-title").value, $("#i-text").value);
      const e = $("#i-msg"); e.textContent = m || "Sending"; e.className = m ? "neg" : "muted";
      return;
    }
    case "install": return drawUpdate(await api().update_install());
    case "check-update": return drawUpdate(await api().update_check());
  }
});
document.addEventListener("keydown", ev => {
  if (ev.key === "Escape" && !$("#scrim").hidden) closeDialog();
  if (ev.key === "Enter" && form && ev.target.matches("#dlg input")) sendForm();
  if ((ev.key === "Enter" || ev.key === " ") && ev.target.matches("[role=button]")) { ev.preventDefault(); ev.target.click(); }
});

document.addEventListener("input", ev => { if (ev.target.id === "gd-find") { guideFind = ev.target.value; drawTable(); } });

// ---------------------------------------------------------------- from Python
window.RC = {
  model(m) {
    const was = M;
    M = m;
    if (was && was.sel !== m.sel) opened.clear();
    if (was && was.theme !== m.theme) { forget(""); }
    drawSide();
    if (view === "game") drawGame();
    else if (view === "free" && was && JSON.stringify(was.fetch) !== JSON.stringify(m.fetch)) {
      if (Object.keys(was.fetch).join() !== Object.keys(m.fetch).join()) freshFree(); else drawFree();
    } else if (view === "profile" && was && JSON.stringify(was.profile) !== JSON.stringify(m.profile)) api().profile().then(drawProfile);
  },
  event(tag, data) {
    if (tag === "profile" && view === "profile") api().profile().then(drawProfile);
    else if (tag === "board") drawBoard(data);
    else if (tag === "ideas") drawIdeas(data);
    else if (tag === "idea_msg") {
      const e = $("#i-msg");
      if (e) { e.textContent = data.text; e.className = data.error ? "neg" : "pos"; }
      if (data.sent) { $("#i-title").value = ""; $("#i-text").value = ""; }
    } else if (tag === "update" && view === "update") drawUpdate(data);
    else if (tag === "form" && form) {
      if (data.error) { $("#f-msg").textContent = data.error; $("#f-msg").className = "m err"; }
      else if (data.next) openForm(data.next, data.email);
      else if (data.done) { closeDialog(); if (view === "profile") api().profile().then(drawProfile); }
    }
  },
};

onBridge(async () => { RC.model(await api().hello()); });
