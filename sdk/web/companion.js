// The game's side of the Retro Companion link, for games that run in a page. MIT licence, see sdk/README.md.
//
//     <script src="companion.js"></script>
//     Companion.unlock("first_light");
//
// Opened from anywhere else (your site, itch.io), every call only remembers what was earned in the page's
// own storage. Opened from the companion, the page's address holds the link and everything is reported.
"use strict";
const Companion = (() => {
  const KEY = "retro_companion", QUEUE = 200;
  const local = /(^|\.)localhost$|^127\.0\.0\.1$/.test(location.hostname);
  const at = local ? location.pathname.match(/^\/g\/[^/]+/) : null;
  let link = at ? at[0] : "", busy = false, misses = 0;
  const queue = [], mine = {earned: [], steps: []};
  try {
    const d = JSON.parse(localStorage.getItem(KEY) || "{}");
    for (const k of ["earned", "steps"]) if (Array.isArray(d[k])) mine[k] = d[k];
  } catch (e) { /* no storage: it is remembered until the page closes */ }
  const keep = () => { try { localStorage.setItem(KEY, JSON.stringify(mine)); } catch (e) { /* the same */ } };

  function send(m) {
    if (!link) return;
    if (m.type === "show") for (let i = queue.length - 1; i > 0; i--) if (queue[i].type === "show") queue.splice(i, 1);
    if (queue.length < QUEUE) queue.push(m);
    next();
  }
  async function next() {
    if (busy || !link || !queue.length) return;
    busy = true;
    let wait = 0;
    try {
      const r = await fetch(link + "/rc/event", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(queue[0]), keepalive: true});
      if (r.status === 404) throw new Error("the companion is gone");
      misses = 0;
      queue.shift();
      if (r.ok) api.active = true;
      else console.warn("Retro Companion: " + (await r.json()).error);
    } catch (e) {
      if (++misses >= 3) { link = ""; api.active = false; queue.length = 0; }
      wait = 1000;
    }
    busy = false;
    if (queue.length) setTimeout(next, wait);
  }
  const once = (list, id, m) => { if (!mine[list].includes(id)) { mine[list].push(id); keep(); send(m); } };

  const api = {
    active: false,                                                      // true once the companion has answered
    earned: () => [...mine.earned],
    unlock: id => once("earned", id, {type: "achievement", id}),        // an achievement is earned
    progress: (id, value) => send({type: "achievement", id, value}),    // how far a counted one is
    step: id => once("steps", id, {type: "step", id}),                  // a step of the walkthrough is done
    display: (view, summary = "") => send({type: "show", view, summary}), // the overlay, and the line in the library
    note: text => send({type: "log", text}),                            // a line for the overlay's log
    saved: (text = "") => send({type: "save", text}),
    paused: on => send({type: "pause", on: !!on}),                      // play time stands still while it is on
    finished: () => send({type: "finished"}),
  };
  send({type: "hello", earned: mine.earned, steps: mine.steps});
  return api;
})();
