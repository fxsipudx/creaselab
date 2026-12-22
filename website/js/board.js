(function () {
  "use strict";
  var E = ENGINE;
  var $ = function (id) { return document.getElementById(id); };
  var fields = {
    completed: { el: $("completed"), key: "o", min: 6, max: 19, name: "Overs" },
    score: { el: $("score"), key: "s", min: 0, max: 349, name: "Score" },
    wickets: { el: $("wickets"), key: "w", min: 0, max: 9, name: "Wickets" },
    target: { el: $("target"), key: "t", min: 1, max: 350, name: "Target" }
  };
  var names = Object.keys(fields);

  function pct(p) {
    if (p > 0 && p < 0.01) return "under 1%";
    if (p < 1 && p > 0.99) return "over 99%";
    return Math.round(p * 100) + "%";
  }
  function plural(n, word) { return n + " " + word + (n === 1 ? "" : "s"); }

  function read() {
    var s = {}, ok = true;
    names.forEach(function (n) {
      var f = fields[n], raw = f.el.value.trim(), v = Number(raw), msg = "";
      if (raw === "" || Math.floor(v) !== v || v < f.min || v > f.max) {
        msg = "Enter " + f.min + " to " + f.max;
      }
      f.error = msg;
      s[n] = v;
    });
    if (!fields.score.error && !fields.target.error && s.target <= s.score) {
      fields.target.error = "Must be above " + s.score;
    }
    names.forEach(function (n) {
      var f = fields[n];
      $(n + "-error").textContent = f.error;
      f.el.setAttribute("aria-invalid", f.error ? "true" : "false");
      if (f.error) ok = false;
      document.querySelectorAll('[data-for="' + n + '"]').forEach(function (b) {
        var next = s[n] + Number(b.dataset.step);
        b.disabled = next < f.min || next > f.max;
      });
    });
    return ok ? s : null;
  }

  function drawModel(s) {
    var m = Engine.leverage(E, s);
    $("model-yes").hidden = !m;
    $("model-no").hidden = !!m;
    if (!m) return;
    $("chance").textContent = pct(m.chasing);
    $("bar").style.width = 100 * m.chasing + "%";
    $("chasing-end").textContent = "Chasing " + pct(m.chasing);
    $("defending-end").textContent = "Defending " + pct(1 - m.chasing);
    var run = m.extraRunChaserPp;
    $("price").textContent =
      (m.afterWicket === null
        ? "One more wicket ties the regulation scores, so the chase is not a guaranteed loss. Any tiebreak is outside this estimate. "
        : s.wickets === 9
        ? "One wicket ends the chase. "
        : "With one more wicket down at this score, the estimate is " + pct(m.afterWicket) + ". ") +
      (s.target - s.score === 1
        ? "One run wins it."
        : "One more run on the board moves it by " + (run < 0.1 ? "less than 0.1" : run.toFixed(1)) + " points.");
  }

  function row(id, r) {
    $(id).textContent = r.matches ? r.count + " of " + r.matches : "No record";
  }

  function drawPast(s) {
    var e = Engine.evidence(E, s), w = e.won;
    $("past-title").textContent = w.matches
      ? "Chasing side won " + w.count + " of " + plural(w.matches, "chase") + " like this"
      : "No IPL chase since 2023 stood quite here";
    var box = $("tally");
    box.textContent = "";
    for (var i = 0; i < w.matches; i++) {
      var d = document.createElement("i");
      if (i < w.count) d.className = "won";
      box.appendChild(d);
    }
    $("past-range").textContent = !w.matches
      ? "Try a score or a target closer to the usual range."
      : (w.matches < 15 ? "That is a thin sample. " : "") +
        "Allowing for sample size, the underlying rate could sit anywhere from " +
        pct(w.low) + " to " + pct(w.high) + ".";
    var pace = Math.ceil((s.target - s.score) / (20 - s.completed));
    $("over-title").textContent = "Over " + (s.completed + 1) + " needs " + pace;
    row("met", e.metPace);
    row("met-safe", e.metPaceNoLoss);
    row("fell", e.wicket);
    $("median").textContent = e.medianRuns === null ? "No record" : String(e.medianRuns);
  }

  function draw() {
    var s = read();
    $("answer").classList.toggle("stale", !s);
    if (!s) {
      $("equation").textContent = "Fix the marked plate to update the answer.";
      return;
    }
    var need = s.target - s.score, balls = 120 - 6 * s.completed;
    $("equation").textContent =
      need + " needed off " + balls + " balls with " + plural(10 - s.wickets, "wicket") +
      " in hand, " + (need * 6 / balls).toFixed(1) + " an over.";
    drawModel(s);
    drawPast(s);
    var q = names.map(function (n) { return fields[n].key + "=" + s[n]; }).join("&");
    try { history.replaceState(null, "", "#" + q); } catch (err) { /* some previews block this */ }
  }

  function set(o) {
    names.forEach(function (n) { if (o[n] !== undefined) fields[n].el.value = o[n]; });
    draw();
    match();
  }

  names.forEach(function (n) { fields[n].el.addEventListener("input", function () { draw(); match(); }); });
  document.querySelectorAll("[data-step]").forEach(function (b) {
    b.addEventListener("click", function () {
      var o = {}, n = b.dataset.for, f = fields[n];
      o[n] = Math.min(f.max, Math.max(f.min, (Number(f.el.value) || 0) + Number(b.dataset.step)));
      set(o);
    });
  });

  /* Famous chases: showing a player puts that chase on the board. */
  var track = $("track"), slides = [].slice.call(track.children), at = 0, timer;
  var tabs = [].slice.call(document.querySelectorAll("[data-slide]"));
  function mark(i) {
    at = i;
    slides.forEach(function (s, j) { s.inert = j !== i; });
    match();
  }
  /* A player is only marked while their chase is the one on the board. */
  function match() {
    var now = names.map(function (n) { return Number(fields[n].el.value); }).join(",");
    tabs.forEach(function (t, j) { t.setAttribute("aria-pressed", String(j === at && slides[j].dataset.load === now)); });
  }
  function load(i) {
    mark(i);
    var v = slides[i].dataset.load.split(",").map(Number);
    set({ completed: v[0], score: v[1], wickets: v[2], target: v[3] });
  }
  function go(i) {
    i = (i + slides.length) % slides.length;
    var calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
    var far = Math.abs(i - at) > 1;
    load(i);
    track.scrollTo({ left: i * track.clientWidth, behavior: calm || far ? "auto" : "smooth" });
  }
  tabs.forEach(function (t, i) { t.addEventListener("click", function () { go(i); }); });
  $("prev").addEventListener("click", function () { go(at - 1); });
  $("next").addEventListener("click", function () { go(at + 1); });
  track.addEventListener("scroll", function () {
    clearTimeout(timer);
    timer = setTimeout(function () {
      var i = Math.round(track.scrollLeft / track.clientWidth);
      if (i !== at && slides[i]) load(i);
    }, 120);
  }, { passive: true });
  window.addEventListener("resize", function () { track.scrollLeft = at * track.clientWidth; });
  mark(0);
  track.scrollLeft = 0;

  $("copy").addEventListener("click", function () {
    var done = function (t) { $("copied").textContent = t; };
    if (!navigator.clipboard) return done("Copy the address from the address bar.");
    navigator.clipboard.writeText(location.href).then(
      function () { done("Link copied."); },
      function () { done("Copy the address from the address bar."); }
    );
  });
  function fromHash() {
    var p = new URLSearchParams(location.hash.slice(1)), o = {};
    names.forEach(function (n) { if (p.has(fields[n].key)) o[n] = p.get(fields[n].key); });
    if (Object.keys(o).length === 4) set(o); else draw();
  }
  window.addEventListener("hashchange", fromHash);
  fromHash();
})();
