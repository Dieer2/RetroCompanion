// Motion that explains something, and nothing else:
//  - a figure draws itself once, when it scrolls into view
//  - the list at the side of an article ticks off what you have read, the way the program ticks off steps
// Visitors who ask their system for reduced motion get the figures at once.
(function () {
  var still = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;
  var marked = document.querySelectorAll("[data-reveal]");
  if (marked.length && !still && "IntersectionObserver" in window) {
    document.documentElement.classList.add("js");
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) { if (e.isIntersecting) { e.target.classList.add("seen"); io.unobserve(e.target); } });
    }, { rootMargin: "0px 0px -12% 0px" });
    marked.forEach(function (el) {          // what is on screen at load is shown at once, the rest when it scrolls in
      var r = el.getBoundingClientRect();
      if (r.top < innerHeight && r.bottom > 0) el.classList.add("seen"); else io.observe(el);
    });
  }

  // on a phone the header's links are a row that scrolls: bring the current one into it
  var on = document.querySelector(".top nav a.on"), row = on && on.parentNode;
  if (row && row.scrollWidth > row.clientWidth) row.scrollLeft = on.offsetLeft - row.offsetLeft - row.clientWidth / 2 + on.offsetWidth / 2;

  var toc = document.querySelector(".toc ol");
  if (!toc) return;
  var rows = Array.prototype.map.call(toc.children, function (li) {
    return { li: li, head: document.getElementById(li.firstElementChild.getAttribute("href").slice(1)) };
  });
  var now = -2, queued = false;
  function where() {
    queued = false;
    var line = innerHeight * 0.35, k = -1;
    rows.forEach(function (r, i) { if (r.head.getBoundingClientRect().top < line) k = i; });
    if (innerHeight + scrollY > document.documentElement.scrollHeight - 4) k = rows.length - 1;
    if (k === now) return;
    now = k;
    rows.forEach(function (r, i) { r.li.className = i < k ? "past" : i === k ? "on" : ""; });
    var li = rows[Math.max(k, 0)].li, box = toc.scrollWidth > toc.clientWidth ? toc : null;
    if (box) box.scrollTo({ left: li.offsetLeft - 20, behavior: still ? "auto" : "smooth" });
    else { var side = toc.parentNode; side.scrollTop = li.offsetTop - side.clientHeight / 2; }
  }
  addEventListener("scroll", function () { if (!queued) { queued = true; requestAnimationFrame(where); } }, { passive: true });
  where();
})();
