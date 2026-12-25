(function () {
  "use strict";
  var root = document.documentElement;
  var all = function (sel, box) { return [].slice.call((box || document).querySelectorAll(sel)); };
  var byId = function (id) { return document.getElementById(id); };

  // Theme: the site's own setting. It is stored only when the visitor presses the button.
  var button = byId("themeToggle");
  function dress(theme, chosen) {
    root.setAttribute("data-theme", theme);
    if (chosen) { try { localStorage.setItem("nmai-theme", theme); } catch (e) { /* the page still changes */ } }
    button.textContent = theme === "dark" ? "Light theme" : "Dark theme";
    button.setAttribute("aria-label", theme === "dark" ? "Switch to light theme" : "Switch to dark theme");
    button.hidden = false;
  }
  dress(root.getAttribute("data-theme") || "light");
  button.addEventListener("click", function () { dress(root.getAttribute("data-theme") === "dark" ? "light" : "dark", true); });

  // Places: one shows at a time. An address inside a place opens the place and every fold above it, and the keyboard goes along.
  var tabs = all(".places a"), report = function () {};
  function show(place) {
    root.setAttribute("data-place", place);
    tabs.forEach(function (a) {
      if (a.getAttribute("href") === "#" + place) { a.setAttribute("aria-current", "true"); } else { a.removeAttribute("aria-current"); }
    });
    report();
  }
  function reach(el) {
    var at = el.tagName === "DETAILS" ? el.querySelector("summary") : el;
    if (["A", "BUTTON", "SUMMARY", "INPUT", "SELECT"].indexOf(at.tagName) < 0) { at.setAttribute("tabindex", "-1"); }
    at.focus({preventScroll: true});
  }
  function rise() {                                                     // from far down back to the start of the place
    var top = document.querySelector(".head").getBoundingClientRect().bottom + scrollY;
    if (scrollY > top) { scrollTo(0, top); }
  }
  function follow(jump) {
    var name = location.hash.slice(1);
    try { name = decodeURIComponent(name); } catch (e) { /* an address with a broken sign */ }
    var target = byId(name || "news");
    var place = target && target.closest(".place");
    show(place ? place.id : root.getAttribute("data-place"));           // "How it works" lies outside: the open place stays
    if (!target) { return; }
    for (var box = target; box; box = box.parentElement) { if (box.tagName === "DETAILS") { box.open = true; } }
    if (jump) { reach(target); target.scrollIntoView(); }
  }
  tabs.forEach(function (a) {
    a.addEventListener("click", function (event) {
      if (event.ctrlKey || event.metaKey || event.shiftKey) { return; }
      event.preventDefault();
      history.pushState(null, "", a.getAttribute("href"));
      follow(false); rise();
    });
  });
  document.querySelector(".skip-link").addEventListener("click", function (event) {      // to the place that is open, without changing it
    event.preventDefault(); reach(byId("main")); byId("main").scrollIntoView();
  });
  addEventListener("popstate", function () { follow(true); });
  addEventListener("hashchange", function () { follow(true); });
  follow(!!location.hash);

  // Finding: one search over every place; the buttons and boxes belong to the place they stand in. A number is what one sees there.
  var term = byId("q"), older = document.querySelector(".older"), conflict = byId("conflictonly"), single = byId("topic");
  var kinds = all(".f-kind"), topics = all("[data-topics]"), radar = all("[data-radar]"), shelves = all("#more .shelf"), opened = [];
  var names = {news: "News", rules: "Rules", models: "Models", more: "More"}, hits = {}, shown = {};
  var words = function (row) {
    return all(".hl,.one,summary,[data-s],td", row).map(function (x) { return x.textContent; }).join(" ").toLowerCase();
  };
  var rows = {news: all("#news .n"), rules: all("#rules .r"), models: all("#models tbody tr"),
    more: all("#more .find,#more .watch-row,#more .watch-record")};
  Object.keys(rows).forEach(function (place) {
    rows[place] = rows[place].map(function (row) { return {row: row, text: place === "more" ? row.textContent.toLowerCase() : words(row)}; });
  });
  var list = function (row, name) { return (row.getAttribute(name) || "").split(" "); };
  var meets = function (wanted, has) { return !wanted.length || has.some(function (x) { return wanted.indexOf(x) > -1; }); };
  var on = function (buttons) { return buttons.filter(function (b) { return b.getAttribute("aria-pressed") === "true"; })[0]; };
  var group = function (kind) { return radar.filter(function (b) { return b.getAttribute("data-radar") === kind; }); };
  function choose(buttons, one) {
    buttons.forEach(function (b) { b.setAttribute("aria-pressed", b === one ? "true" : "false"); });
  }
  // A fold with a hit opens by itself and closes again with the search. What a reader opened stays as it is.
  function unfold(el) {
    for (var box = el.parentElement; box; box = box.parentElement) {
      if (box.tagName === "DETAILS" && !box.open) { box.open = true; opened.push(box); }
    }
  }
  function apply() {
    var t = term.value.toLowerCase().trim(), topic = on(topics), region = on(group("jur"));
    var wanted = single.value ? [single.value === "none" ? "" : single.value] : (topic ? topic.getAttribute("data-topics").split(" ").filter(Boolean) : []);
    var open = kinds.filter(function (b) { return b.checked; }).map(function (b) { return b.value; });
    var pri = on(group("pri")) ? on(group("pri")).getAttribute("data-values").split(" ").filter(Boolean) : [];
    var jur = region ? region.getAttribute("data-values") : "";        // one name, which may be two words
    var pass = {
      news: function (r) { return meets(wanted, list(r, "data-t")) && (!kinds.length || meets(open, list(r, "data-k")) && open.length > 0) &&
        (!conflict.checked || r.hasAttribute("data-c")); },
      rules: function (r) { return meets(pri, [r.getAttribute("data-p")]) && (!jur || r.getAttribute("data-j") === jur); }
    };
    var narrowed = wanted.length || conflict.checked || open.length < kinds.length;
    opened.forEach(function (box) { box.open = false; }); opened = [];
    Object.keys(rows).forEach(function (place) {
      hits[place] = shown[place] = 0;
      rows[place].forEach(function (x) {
        var found = !t || x.text.indexOf(t) > -1, stays = found && (!pass[place] || pass[place](x.row));
        x.row.hidden = !stays;
        if (found) { hits[place] += 1; }
        if (stays) {
          shown[place] += 1;
          if (t && place === "more" || (t || narrowed) && older && older.contains(x.row)) { unfold(x.row); }
        }
      });
      var n = document.querySelector('.places a[href="#' + place + '"] span');
      n.textContent = t ? shown[place] : n.getAttribute("data-n");
    });
    shelves.forEach(function (box) { box.hidden = !!t && !box.querySelector(".find:not([hidden]),.watch-row:not([hidden]),.watch-record:not([hidden])"); });
    ["news", "rules"].forEach(function (place) {
      all("#" + place + " .day").forEach(function (day) { day.hidden = !day.querySelector(".rows>li:not([hidden])"); });
    });
    byId("count").textContent = t || narrowed ? shown.news + " of " + rows.news.length + " items" : "";
    byId("radar-count").textContent = shown.rules + " of " + rows.rules.length + " documents shown";
    byId("feed-empty").hidden = shown.news > 0;
    byId("radar-empty").hidden = shown.rules > 0;
    byId("models-empty").hidden = shown.models > 0;
    report();
  }
  // What the search found in the place that is open and where else, for the eye and in one spoken sentence.
  report = function () {
    var place = root.getAttribute("data-place"), t = term.value.trim(), more = hits[place] - shown[place], said;
    if (shown[place] === undefined) { return; }
    byId("found").hidden = !t;
    if (t) {
      said = "\u201c" + t + "\u201d: " + (shown[place] || "nothing") + " in " + names[place] + ".";
      byId("found-here").textContent = said;
      byId("found-all").hidden = !more;
      byId("found-all").textContent = "Show " + more + " more that the buttons hide";
      var other = all("#found a").filter(function (a) {
        var key = a.getAttribute("href").slice(1);
        a.hidden = key === place || !shown[key];
        a.textContent = a.hidden ? "" : shown[key] + " in " + names[key];
        return !a.hidden;
      });
      byId("found-else").textContent = other.length ? "Elsewhere:" : "Nothing in the other places.";
      if (more) { said += " " + more + " more hidden by the buttons."; }
      said += " " + (other.length ? "Elsewhere: " + other.map(function (a) { return a.textContent; }).join(", ") + "." : "Nothing in the other places.");
    } else {
      said = place === "news" ? byId("count").textContent : place === "rules" ? byId("radar-count").textContent : "";
    }
    if (byId("said").textContent !== said) { byId("said").textContent = said; }
  };
  function clear(place) {
    if (place === "rules") { ["pri", "jur"].forEach(function (kind) { choose(group(kind), group(kind).filter(function (b) { return !b.getAttribute("data-values"); })[0]); }); }
    if (place === "news") { choose(topics, topics[0]); single.value = ""; conflict.checked = false; kinds.forEach(function (b) { b.checked = true; }); }
  }
  byId("found-all").addEventListener("click", function () { clear(root.getAttribute("data-place")); apply(); reach(byId("main")); });
  topics.forEach(function (b) { b.addEventListener("click", function () { choose(topics, b); single.value = ""; apply(); }); });
  radar.forEach(function (b) { b.addEventListener("click", function () { choose(group(b.getAttribute("data-radar")), b); apply(); }); });
  single.addEventListener("change", function () { choose(topics, topics[0]); apply(); });
  kinds.concat(conflict).forEach(function (b) { b.addEventListener("change", apply); });
  var pause;
  term.addEventListener("input", function () { clearTimeout(pause); pause = setTimeout(function () { apply(); rise(); }, 200); });      // not at every letter
  apply();

  // A part that was not renewed says so (boardAges, in the head of the page). An age is worked out when the page is read:
  // written into the page it would stand still.
  all("[data-age]").forEach(function (el) {
    var days = Math.floor((Date.now() - Date.parse(el.getAttribute("data-age"))) / 864e5);
    el.textContent = days > 1 ? ", " + days + " days ago" : "";
  });
  boardAges(); setInterval(boardAges, 6e5);

  // Prices are renewed twice a weekday. They are read again while the page is open.
  var months = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
  function day(stamp, short) {
    var p = /^(\d{4})-(\d\d)-(\d\d)/.exec(stamp || "");
    return p ? +p[3] + " " + (short ? months[p[2] - 1].slice(0, 3) : months[p[2] - 1] + " " + p[1]) : "";
  }
  function paint(mk) {
    var parts = {i: mk.indices || {}, e: mk.equities || {}}, dates = [];
    Object.keys(parts).forEach(function (p) { Object.keys(parts[p]).forEach(function (k) { dates.push(parts[p][k].asof || ""); }); });
    var newest = dates.sort().pop() || "";
    if (byId("mktasof")) { byId("mktasof").textContent = day(newest); }
    var seen = byId("mktseen"), at = new Date(mk.generated || "");
    if (seen && !isNaN(at)) {
      seen.textContent = at.getUTCDate() + " " + months[at.getUTCMonth()] + ", " + at.toISOString().slice(11, 16) + " UTC";
      seen.parentElement.setAttribute("data-ts", at.toISOString()); boardAges();
    }
    all("[data-mkt]").forEach(function (el) {
      var key = el.getAttribute("data-mkt").split(":"), q = (parts[key[0]] || {})[key[1]];
      if (!q || typeof q.value !== "number") { return; }               // an empty answer leaves the last price with its own date
      var dp = +(el.getAttribute("data-dp") || 2), set = function (cls, text) { var x = el.querySelector(cls); if (x) { x.textContent = text; } };
      set("b", (el.getAttribute("data-pre") || "") + q.value.toLocaleString("en-GB", {minimumFractionDigits: dp, maximumFractionDigits: dp}));
      set(".pct", q.change_pct === null || q.change_pct === undefined ? "" : (q.change_pct >= 0 ? "+" : "") + q.change_pct.toFixed(2) + "%");
      set("time", day(q.asof));
      set("i", (q.asof && q.asof < newest && !el.querySelector("time") ? "from " + day(q.asof, true) : "") + (q.stale ? " (previous close carried forward)" : ""));
    });
  }
  function quotes() {
    fetch("data/market.json", {cache: "no-store"}).then(function (r) { return r.ok ? r.json() : null; })
      .then(function (mk) { if (mk) { paint(mk); } }).catch(function () { /* the built prices stay */ });
  }
  if (location.protocol !== "file:" && document.querySelector("[data-mkt]")) { quotes(); setInterval(quotes, 6e4); }
})();
