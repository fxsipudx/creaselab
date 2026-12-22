(function () {
  "use strict";
  var NS = "http://www.w3.org/2000/svg", svg = document.getElementById("calibration");
  var L = 52, T = 14, W = 500, H = 380, out = document.getElementById("readout");
  function add(tag, attrs, parent, text) {
    var n = document.createElementNS(NS, tag);
    Object.keys(attrs).forEach(function (k) { n.setAttribute(k, attrs[k]); });
    if (text) n.textContent = text;
    (parent || svg).appendChild(n);
    return n;
  }
  var x = function (p) { return L + p * W; }, y = function (p) { return T + (1 - p) * H; };
  var pc = function (p) { return Math.round(100 * p) + "%"; };
  [0, 0.25, 0.5, 0.75, 1].forEach(function (t) {
    add("line", { class: "grid", x1: L, x2: L + W, y1: y(t), y2: y(t) });
    add("text", { x: L - 10, y: y(t) + 5, "text-anchor": "end" }, svg, pc(t));
    add("text", { x: x(t), y: T + H + 24, "text-anchor": "middle" }, svg, pc(t));
  });
  add("line", { class: "ideal", x1: x(0), y1: y(0), x2: x(1), y2: y(1) });
  add("text", { x: L + W / 2, y: T + H + 50, "text-anchor": "middle" }, svg, "Estimate for the chasing side after 10 overs");
  EVIDENCE.bins.forEach(function (b) {
    var rate = b.won / b.n;
    var line = "Estimates averaging " + pc(b.predicted) + ": chasing side won " + b.won + " of " + b.n +
      ", or " + pc(rate) + ". Sampling range " + pc(b.low) + " to " + pc(b.high) + ".";
    var g = add("g", { class: "pt", tabindex: "0", role: "img", "aria-label": line });
    add("line", { class: "ci", x1: x(b.predicted), x2: x(b.predicted), y1: y(b.low), y2: y(b.high) }, g);
    add("circle", { class: "dot", cx: x(b.predicted), cy: y(rate), r: 8 }, g);
    add("rect", { class: "hit", x: x(b.predicted) - 28, y: T, width: 56, height: H }, g);
    add("text", { class: "v", x: x(b.predicted) + (b.predicted > 0.8 ? -14 : 14), y: y(rate) + (b.predicted > 0.8 ? -8 : 18), "text-anchor": b.predicted > 0.8 ? "end" : "start" }, g, pc(rate));
    ["mouseenter", "focus", "click"].forEach(function (e) { g.addEventListener(e, function () { out.textContent = line; }); });
  });
})();
