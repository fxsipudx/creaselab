(function () {
  "use strict";
  var SHORT = {
    "Mumbai Indians": "Mumbai", "Kolkata Knight Riders": "Kolkata", "Kings XI Punjab": "Punjab",
    "Rajasthan Royals": "Rajasthan", "Sunrisers Hyderabad": "Hyderabad",
    "Royal Challengers Bangalore": "Bangalore", "Delhi Daredevils": "Delhi"
  };
  var MONTH = { "04": "April", "05": "May" };
  var list = document.getElementById("fixtures"), pick = document.getElementById("match");
  var body = document.getElementById("rows");
  function el(tag, text, cls) {
    var n = document.createElement(tag);
    if (text !== undefined) n.textContent = text;
    if (cls) n.className = cls;
    return n;
  }
  function day(c, long) {
    var p = c.date.split("-");
    return Number(p[2]) + " " + (long ? MONTH[p[1]] : MONTH[p[1]].slice(0, 3));
  }
  function stage(c) { return c.date === "2018-05-27" ? ", final" : c.date === "2018-05-22" ? ", qualifier" : ""; }
  function pct(p) { return p < 0.1 ? (100 * p).toFixed(1) + "%" : Math.round(100 * p) + "%"; }
  function hits(c) { return c.decisions.filter(function (d) { return d.category === d.top; }).length; }

  function show(i) {
    var c = CSK[i];
    [].forEach.call(list.querySelectorAll("button"), function (b, j) { b.setAttribute("aria-pressed", String(i === j)); });
    pick.value = String(i);
    document.getElementById("title").textContent = "Against " + SHORT[c.opponent] + ", " + day(c, true) + stage(c);
    document.getElementById("summary").textContent =
      "Chennai " + (c.won ? "won" : "lost") + " and bowled " + (c.chase ? "first" : "second") +
      ". The model’s first choice matched " + hits(c) + " of " + c.decisions.length + " calls.";
    body.textContent = "";
    c.decisions.forEach(function (d) {
      var p = d.probs[d.category], tr = el("tr", undefined, p < 0.1 ? "long" : "");
      var over = el("th", String(d.over)); over.scope = "row"; tr.appendChild(over);
      var who = el("td");
      who.appendChild(el("span", d.actual, "who"));
      who.appendChild(el("span", d.category === d.top
        ? (d.category === "OTHER" ? "As expected, someone new" : "As expected")
        : "Model expected " + (d.top === "OTHER" ? "someone new" : d.top) + ", " + pct(d.probs[d.top]), "small muted"));
      tr.appendChild(who);
      var ch = el("td"); ch.appendChild(document.createTextNode(pct(p)));
      var bar = el("span", undefined, "chance"), fill = el("i");
      fill.style.width = 100 * p + "%"; bar.setAttribute("aria-hidden", "true");
      bar.appendChild(fill); ch.appendChild(bar); tr.appendChild(ch);
      tr.appendChild(el("td", d.score + "/" + d.wickets, "r"));
      tr.appendChild(el("td", d.runs + (d.falls ? ", " + d.falls + " out" : ""), "r"));
      body.appendChild(tr);
    });
    try { history.replaceState(null, "", "#" + c.date); } catch (err) { /* some previews block this */ }
  }

  CSK.forEach(function (c, i) {
    var li = el("li"), b = el("button"); b.type = "button";
    b.appendChild(el("span", day(c)));
    b.appendChild(el("span", SHORT[c.opponent] + stage(c)));
    b.appendChild(el("span", hits(c) + " of " + c.decisions.length, "num"));
    b.addEventListener("click", function () { show(i); });
    li.appendChild(b); list.appendChild(li);
    var o = el("option", day(c) + ", " + SHORT[c.opponent] + stage(c)); o.value = String(i); pick.appendChild(o);
  });
  pick.addEventListener("change", function () { show(Number(pick.value)); });
  function fromHash() {
    var at = CSK.findIndex(function (c) { return "#" + c.date === location.hash; });
    show(at < 0 ? CSK.length - 1 : at);
  }
  window.addEventListener("hashchange", fromHash);
  fromHash();
})();
