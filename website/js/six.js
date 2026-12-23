/* The next six balls, and the rest of this over: ten boxes each. A port of judge/six_chain.py,
   judge/six_direct.py and blend() in judge/six_end.py; change nothing here without them.
   M is SIX from six-model.js (companion/six_model.py). x holds the 37 columns of blocks A, B and C. Boxes: judge/next1.py. */
(function (root) {
  "use strict";

  var NG = 16, NF = 90, RCAP = 25, STATES = 7 * RCAP * 4 * 16, NACC = 5;

  /* ---- the chain: one ball at a time, summed over a compressed state ----
     State after k legal balls: runs r, new wickets nw (3 = 3 or more), cfg = bit 0/1 a new batter at
     crease place 0/1, bit 2 which place is on strike, bit 3 free hit. acc holds, per state, the summed
     (balls faced by place 0 and 1, their runs, legal balls since a wicket). */
  var mass = new Float64Array(STATES), acc = new Float64Array(STATES * NACC), f = new Float64Array(NF),
    p = new Float64Array(NG), six = new Float64Array(10 + RCAP), over = new Float64Array(10 + RCAP);

  /* The 90 live features of one ball (block D's 27 are always zero and are left out). */
  function feats(v) {
    var i, lg = v.league, inn = v.innings, lb = v.legal_bowled, ob = v.over_balls;
    for (i = 0; i < NF; i++) f[i] = 0;
    var o = Math.min(Math.floor(lb / 6), 19), death = o >= 15 ? 1 : 0, pp = o < 6 ? 1 : 0;
    var w = Math.min(v.wickets | 0, 9), left = Math.max(v.legal_left, 1);
    f[0] = 1; f[1] = lg; f[2] = inn; f[3] = lg * inn; f[4] = (v.par - 166) / 10;
    f[5 + o] = 1;
    f[25 + Math.min(ob | 0, 5)] = 1;
    f[31] = lg * pp; f[32] = lg * death;
    if (w > 0) f[32 + w] = 1;
    f[42] = w / 10 * lb / 120; f[43] = w / 10 * death;
    f[44] = (v.score - v.par * lb / 120) / 20;
    f[45] = (v.score * 6 / Math.max(lb, 12) - v.par / 20) / 3;
    if (inn > 0) {
      var rr = Math.min(v.req_rate, 36) / 6, need = v.runs_needed;
      f[46] = rr; f[47] = rr * rr / 6;
      f[48] = need <= 6 ? 1 : 0;
      f[49] = 6 < need && need <= 15 ? 1 : 0;
      f[50] = rr > 2 ? 1 : 0;
      f[51] = rr < 1 ? 1 : 0;
      f[52] = left <= 30 ? rr : 0;
    }
    f[53] = left <= 6 ? 1 : 0;
    f[54] = left <= 12 ? 1 : 0;
    f[55] = v.runs_l6 / 10; f[56] = v.wkts_l6; f[57] = v.runs_l12 / 20; f[58] = v.wkts_l12;
    var sf = v.str_faced;
    f[59] = Math.log1p(sf); f[60] = sf < 1 ? 1 : 0; f[61] = sf < 6 ? 1 : 0;
    f[62] = sf / 30; f[63] = v.str_runs / 30; f[64] = (v.str_runs + 8) / (sf + 6) - 1.3;
    f[65] = Math.log1p(v.non_faced); f[66] = v.non_runs / 30;
    f[67] = v.since_wkt < 6 ? 1 : 0; f[68] = v.since_wkt / 30;
    f[69] = v.new_batter_unknown; f[70] = v.striker_known; f[71] = Math.log1p(sf) * death;
    f[72] = v.str_bat_runs * 5; f[73] = v.str_bat_out * 50; f[74] = v.non_bat_runs * 5; f[75] = v.non_bat_out * 50;
    f[76] = v.bowl_runs * 5; f[77] = v.bowl_out * 50; f[78] = v.bowl_runs_m * 5; f[79] = v.bowl_out_m * 50;
    f[80] = v.match_runs * 5; f[81] = v.match_out * 50; f[82] = v.special_runs * 5; f[83] = v.special_out * 50;
    f[84] = v.over_begun; f[85] = v.bowlers_averaged / 5; f[86] = v.str_bat_runs * 5 * death;
    f[87] = v.bowl_runs * 5 * v.over_begun; f[88] = v.bowl_out * 50 * v.over_begun;
    f[89] = v.free_hit;
  }

  function group(C, fh) {
    var i, c, W = C.flat, top, tot = 0;
    for (c = 0; c < NG; c++) p[c] = 0;
    for (i = 0; i < NF; i++) {
      var fi = f[i];
      if (fi !== 0) for (c = 0; c < NG; c++) p[c] += fi * W[i * NG + c];
    }
    top = p[0];
    for (c = 1; c < NG; c++) if (p[c] > top) top = p[c];
    for (c = 0; c < NG; c++) p[c] = Math.exp(p[c] - top);
    if (fh) { p[6] *= C.fhm; p[14] *= C.fhm; } /* free hit: only run outs can dismiss */
    for (c = 0; c < NG; c++) tot += p[c];
    for (c = 0; c < NG; c++) p[c] /= tot;
  }

  var NAMES = ("league innings legal_bowled over_balls score wickets par runs_needed req_rate legal_left runs_l6 wkts_l6 " +
    "runs_l12 wkts_l12 str_faced str_runs non_faced non_runs since_wkt new_batter_unknown striker_known partner_known " +
    "str_bat_runs str_bat_out non_bat_runs non_bat_out bowl_runs bowl_out bowl_runs_m bowl_out_m match_runs match_out " +
    "special_runs special_out over_begun bowlers_averaged free_hit").split(" ");
  var v = {};
  NAMES.forEach(function (n) { v[n] = 0; });

  /* The row as it would look after k legal balls, r runs, nw wickets, with mean accumulators a. */
  function virtual(C, x, k, r, nw, cfg, a, moved) {
    var i;
    for (i = 0; i < NAMES.length; i++) v[NAMES[i]] = x[NAMES[i]];
    if (moved) {
      var s = (cfg >> 2) & 1, ob0 = Math.min(x.over_balls, 5), crossed = ob0 + k >= 6;
      var ob = k > 0 ? (ob0 + k) % 6 : x.over_balls;
      v.over_balls = ob;
      v.legal_bowled = Math.min(x.legal_bowled + k, 119);
      v.score = x.score + r;
      v.wickets = x.wickets + nw;
      v.legal_left = Math.max(x.legal_left - k, 1);
      if (x.innings > 0) {
        v.runs_needed = x.runs_needed - r;
        v.req_rate = 6 * v.runs_needed / v.legal_left;
      }
      var a6 = Math.max(6 - k, 0) / 6, a12 = (12 - k) / 12;
      v.runs_l6 = x.runs_l6 * a6 + r;
      v.runs_l12 = x.runs_l12 * a12 + r;
      v.wkts_l6 = x.wkts_l6 * a6 + nw;
      v.wkts_l12 = x.wkts_l12 * a12 + nw;
      /* striker's end (side 0) and the other; place 0 began as striker */
      if ((cfg >> s) & 1) {
        v.str_faced = a[s]; v.str_runs = a[2 + s]; v.str_bat_runs = C.fresh[0]; v.str_bat_out = C.fresh[1];
      } else {
        v.str_faced = (s === 0 ? x.str_faced : x.non_faced) + a[s];
        v.str_runs = (s === 0 ? x.str_runs : x.non_runs) + a[2 + s];
        v.str_bat_runs = s === 0 ? x.str_bat_runs : x.non_bat_runs;
        v.str_bat_out = s === 0 ? x.str_bat_out : x.non_bat_out;
      }
      var q = 1 - s;
      if ((cfg >> q) & 1) {
        v.non_faced = a[q]; v.non_runs = a[2 + q]; v.non_bat_runs = C.fresh[0]; v.non_bat_out = C.fresh[1];
      } else {
        v.non_faced = (q === 0 ? x.str_faced : x.non_faced) + a[q];
        v.non_runs = (q === 0 ? x.str_runs : x.non_runs) + a[2 + q];
        v.non_bat_runs = q === 0 ? x.str_bat_runs : x.non_bat_runs;
        v.non_bat_out = q === 0 ? x.str_bat_out : x.non_bat_out;
      }
      v.since_wkt = a[4];
      if (nw > 0) v.new_batter_unknown = 0;
      v.striker_known = 1;
      if (crossed) { /* next bowler unknown: the average one */
        var ph = C.phase[v.legal_bowled < 36 ? 0 : v.legal_bowled < 90 ? 1 : 2];
        v.bowl_runs = ph[0]; v.bowl_out = ph[1]; v.bowl_runs_m = ph[2]; v.bowl_out_m = ph[3];
        v.match_runs = C.all[0]; v.match_out = C.all[1]; v.special_runs = 0; v.special_out = 0;
        v.over_begun = ob > 0 ? 1 : 0;
        v.bowlers_averaged = ob > 0 ? 1 : ph[4];
      } else if (x.over_begun < 0.5 && ob > 0) {
        v.over_begun = 1; v.bowlers_averaged = 1; v.match_runs = C.all[0]; v.match_out = C.all[1];
      }
    }
    v.free_hit = (cfg >> 3) & 1;
  }

  function box(r) { return r < 4 ? 0 : r < 7 ? 1 : r < 10 ? 2 : r < 15 ? 3 : 4; }

  function finish(out) {
    var i, tot = 0;
    for (i = 0; i < 10; i++) { out[i] += 1e-7; tot += out[i]; }
    for (i = 0; i < 10; i++) out[i] /= tot;
  }

  /* One pass fills six[] and over[]: the over always ends first. [0..9] boxes, [10..34] runs. */
  function chain(C, x) {
    var hover = Math.min(Math.max(1, 6 - (Math.min(x.over_balls, 5) | 0)), Math.max(x.legal_left, 1)) | 0;
    var nballs = Math.min(6, Math.max(x.legal_left, 1)) | 0;
    var chase = x.innings > 0, need = x.runs_needed, wk0 = x.wickets | 0, lb0 = x.legal_bowled | 0;
    var ob0 = Math.min(x.over_balls, 5) | 0, start = x.free_hit > 0 ? 8 : 0;
    var a = [0, 0, 0, 0, 0], n = [0, 0, 0, 0, 0], V = C.V, nv = V.length, i, j, k, r, nw, cfg, c, tot;
    for (i = 0; i < STATES; i++) mass[i] = 0;
    for (i = 0; i < STATES * NACC; i++) acc[i] = 0;
    for (i = 0; i < 10 + RCAP; i++) { six[i] = 0; over[i] = 0; }
    mass[start] = 1; /* k = r = nw = 0 */
    acc[start * NACC + 4] = x.since_wkt;
    for (k = 0; k < nballs; k++)
      for (r = 0; r < RCAP; r++)
        for (nw = 0; nw < 4; nw++)
          for (cfg = 0; cfg < 16; cfg++) {
            var at = ((k * RCAP + r) * 4 + nw) * 16 + cfg, m = mass[at];
            if (m <= 0) continue;
            /* A mean of exactly 6 can come out as 5.999999999999999, and the model asks "under 6?". Put such means right. */
            for (i = 0; i < NACC; i++) { var q = acc[at * NACC + i] / m, near = Math.round(q); a[i] = Math.abs(q - near) < 1e-9 ? near : q; }
            virtual(C, x, k, r, nw, cfg, a, k > 0 || r > 0);
            var fh = (cfg >> 3) & 1;
            feats(v);
            group(C, fh);
            if (r === RCAP - 1) { /* capped: an illegal ball would loop on itself */
              tot = 0;
              for (c = 0; c < 8; c++) tot += p[c];
              for (c = 0; c < NG; c++) p[c] = c < 8 ? p[c] / tot : 0;
            }
            var s = (cfg >> 2) & 1;
            for (j = 0; j < nv; j++) {
              /* V: group, runs, legal, wide, no-ball, wicket, batter runs, runs run, share of the group, partner out, man left faces */
              var e = V[j], pm = m * p[e[0]] * e[8];
              if (pm <= 0) continue;
              var t = e[1], legal = e[2], wk = e[5], bat = e[6];
              var r2 = Math.min(r + t, RCAP - 1), k2 = k + legal, nw2 = Math.min(nw + wk, 3);
              var overEnd = legal === 1 && (ob0 + k2) % 6 === 0;
              var done = k2 >= nballs || lb0 + k2 >= 120 || wk0 + nw + wk >= 10 || (chase && r2 >= need);
              var slot = box(r2) + (nw2 > 0 ? 5 : 0);
              if ((legal === 1 && k2 === hover) || (done && k2 < hover)) { over[slot] += pm; over[10 + r2] += pm; }
              if (done) { six[slot] += pm; six[10 + r2] += pm; continue; }
              var cfg2 = cfg & 7;
              var gone = e[9] ? 1 - s : s; /* a run out can be either man, and either can face next */
              if (wk) cfg2 = (cfg2 | 1 << gone) & 3 | (e[10] ? 1 - gone : gone) << 2;
              else if (e[7] % 2 === 1) cfg2 ^= 4;
              if (overEnd) cfg2 ^= 4;
              if (e[4] > 0 || (e[3] > 0 && fh)) cfg2 |= 8;
              for (i = 0; i < NACC; i++) n[i] = a[i];
              if (e[3] === 0) n[s] += 1;
              n[2 + s] += bat;
              n[4] += legal;
              if (wk) { n[gone] = 0; n[2 + gone] = 0; n[4] = 0; }
              var to = ((k2 * RCAP + r2) * 4 + nw2) * 16 + cfg2;
              mass[to] += pm;
              for (i = 0; i < NACC; i++) acc[to * NACC + i] += pm * n[i];
            }
          }
    finish(six);
    finish(over);
  }

  /* ---- the direct model: a logistic regression and boosted trees on the row itself ---- */

  /* In the order of six_direct.linear_features, restricted to blocks A, B, C. */
  function linear(x, isOver) {
    var F = [], k, i;
    function add(z) { F.push(z); }
    var bowled = x.legal_bowled, left = x.legal_left, inn = x.innings, league = x.league;
    var o = Math.min(Math.floor(bowled / 6), 19);
    var avail = Math.min(left, isOver ? Math.max(6 - x.over_balls, 1) : 6);
    add(league); add(inn);
    for (k = 1; k < 20; k++) add(o === k ? 1 : 0);
    var t = bowled / 120;
    add(t); add(t * t);
    for (k = 1; k < 7; k++) add(x.over_balls === k ? 1 : 0);
    var pp = o < 6 ? 1 : 0, death = o >= 16 ? 1 : 0, mid = 1 - pp - death;
    add(league * pp); add(league * death); add(inn * pp); add(inn * death);
    for (k = 1; k < 6; k++) add(left === k ? 1 : 0);
    add((6 - avail) / 6);
    var w = x.wickets;
    for (k = 1; k < 10; k++) add(w === k ? 1 : 0);
    add(w * pp / 3); add(w * mid / 3); add(w * death / 3); add(w * bowled / 600);
    var par = (x.par - 167) / 10;
    add(par); add(par * death); add(par * pp);
    var rate = (x.score + x.par / 120 * 24) / (bowled + 24) - x.par / 120;
    add(rate * 3); add(rate * 3 * death);
    var need = x.runs_needed, chase = inn;
    [1, 2, 3, 4, 5, 7, 9, 12, 15, 20].forEach(function (g) { add(chase * (need <= g ? 1 : 0)); });
    add(chase * Math.min(need, 30) / 15);
    add(chase * Math.min(need / Math.max(avail, 1), 6) / 3);
    var rr = inn === 1 ? Math.min(x.req_rate, 36) : 0;
    add(rr / 6);
    add(inn * Math.pow((rr - 9) / 6, 2));
    add(Math.max(rr - 12, 0) / 6);
    add(inn * Math.max(7 - rr, 0) / 3);
    add(rr * death / 6);
    add(rr * w / 30);
    add(x.runs_l6 / 6); add(x.runs_l12 / 10); add(x.wkts_l6 / 1); add(x.wkts_l12 / 1);
    ["str", "non"].forEach(function (who) {
      var faced = x[who + "_faced"], runs = x[who + "_runs"];
      add(faced === 0 ? 1 : 0);
      add(Math.log1p(faced) / 2);
      var sr = (runs + 8 * 1.25) / (faced + 8) - 1.25;
      add(sr * 2); add(sr * 2 * death);
    });
    add(Math.log1p(x.since_wkt) / 2);
    add(x.new_batter_unknown); add(x.striker_known); add(x.partner_known); add(x.over_begun); add(x.free_hit);
    for (i = 0; i < RATINGS.length; i++) {
      var z = x[RATINGS[i][0]] * RATINGS[i][1];
      add(z); add(z * death);
    }
    add(x.bowlers_averaged / 4);
    return F;
  }
  var RATINGS = [["str_bat_runs", 8], ["str_bat_out", 80], ["non_bat_runs", 8], ["non_bat_out", 80], ["bowl_runs", 8],
    ["bowl_out", 80], ["bowl_runs_m", 8], ["bowl_out_m", 80], ["match_runs", 8], ["match_out", 80],
    ["special_runs", 8], ["special_out", 80]];

  /* The 37 columns in table order, three limits, all rounded to float32 as sklearn's input is. */
  var tf = new Float64Array(NAMES.length + 3);
  function treeRow(x, isOver) {
    var i, n = NAMES.length;
    for (i = 0; i < n; i++) tf[i] = Math.fround(x[NAMES[i]]);
    var avail = Math.min(x.legal_left, isOver ? Math.max(6 - x.over_balls, 1) : 6);
    tf[n] = Math.fround(avail);
    tf[n + 1] = Math.fround(x.innings === 1 ? x.runs_needed / Math.max(avail, 1) : -1);
    tf[n + 2] = Math.fround((x.score + x.par / 5) / (x.legal_bowled + 24) - x.par / 120);
    return tf;
  }

  function softmax(z) {
    var top = Math.max.apply(null, z), tot = 0, i;
    for (i = 0; i < z.length; i++) { z[i] = Math.exp(z[i] - top); tot += z[i]; }
    for (i = 0; i < z.length; i++) z[i] /= tot;
    return z;
  }

  /* Once per model: each tree's right children, from the preorder node list. */
  function compile(D) {
    var T = D.trees, n = T.f.length, right = new Int32Array(n), miss = new Uint8Array(n), roots = new Int32Array(T.size.length);
    var i, t, at = 0, seen = 0;
    function walk(j) {
      if (T.f[j] < 0) return j + 1;
      right[j] = walk(j + 1);
      return walk(right[j]);
    }
    for (i = 0; i < n; i++) if (T.f[i] >= 0) miss[i] = T.miss.charAt(seen++) === "1" ? 1 : 0;
    for (t = 0; t < T.size.length; t++) { roots[t] = at; walk(at); at += T.size[t]; }
    return { f: new Int32Array(T.f), v: new Float64Array(T.v), right: right, miss: miss, roots: roots };
  }

  function trees(D, c, row) {
    var T = D.trees, K = T.classes.length, z = T.base.slice(), t, out = [0, 0, 0, 0, 0, 0, 0, 0, 0, 0];
    for (t = 0; t < c.roots.length; t++) {
      var j = c.roots[t], g;
      while ((g = c.f[j]) >= 0) {
        var val = row[g];
        j = (val !== val ? c.miss[j] : val <= c.v[j]) ? j + 1 : c.right[j];
      }
      z[t % K] += c.v[j];
    }
    softmax(z);
    for (t = 0; t < K; t++) out[T.classes[t]] = z[t];
    return out;
  }

  function direct(M, D, c, x, isOver) {
    var L = D.lin, F = linear(x, isOver), nf = F.length, K = L.classes.length, i, k;
    var z = L.b.slice(), a = [0, 0, 0, 0, 0, 0, 0, 0, 0, 0], out = [], tot = 0;
    for (k = 0; k < K; k++) for (i = 0; i < nf; i++) z[k] += L.w[k * nf + i] * F[i];
    softmax(z);
    for (k = 0; k < K; k++) a[L.classes[k]] = z[k];
    var b = trees(D, c, treeRow(x, isOver));
    for (i = 0; i < 10; i++) { out[i] = Math.max((1 - M.mix) * a[i] + M.mix * b[i], M.floor); tot += out[i]; }
    for (i = 0; i < 10; i++) out[i] /= tot;
    return out;
  }

  /* ---- the average of the two ----
     Where the chain says a score cannot happen (a chase stops at its target), the direct model has no say. With
     `alone` the chain answers by itself: that did better with 6 or fewer to get. */
  function prepare(M) {
    var flat = new Float64Array(NF * NG), i;
    for (i = 0; i < NF * NG; i++) flat[i] = M.chain.W[i];
    M.chain.flat = flat;
    return { six: compile(M.six), over: compile(M.over) };
  }

  function mean(chainOut, b, alone) {
    var out = [], tot = 0, may = 0, i;
    for (i = 0; i < 10; i++) if (chainOut[i] >= 1e-6) may += b[i];
    for (i = 0; i < 10; i++) { out[i] = (alone ? chainOut[i] : (chainOut[i] + (chainOut[i] >= 1e-6 ? b[i] / may : 0)) / 2) + 1e-9; tot += out[i]; }
    for (i = 0; i < 10; i++) out[i] /= tot;
    return out;
  }

  function runsOnly(o) {
    var out = [], tot = 0, i;
    for (i = 0; i < RCAP; i++) tot += o[10 + i];
    for (i = 0; i < RCAP; i++) out[i] = o[10 + i] / tot;
    return out;
  }

  function check(x) {
    for (var i = 0; i < NAMES.length; i++)
      if (typeof x[NAMES[i]] !== "number" || !isFinite(x[NAMES[i]])) throw new Error("Six: bad column " + NAMES[i]);
  }

  var GROUPS = ["dot", "1", "2", "3", "4-5", "6+", "W", "W+runs", "wd1", "wd2-4", "wd5+", "nb1", "nb2-4", "nb5+", "wd+W", "nb+W"];

  /* The next ball alone, in the order of GROUPS: the chain's first state, the row as it is. */
  function ball(M, x) {
    check(x);
    if (!M.compiled) M.compiled = prepare(M);
    var fh = x.free_hit > 0 ? 1 : 0;
    virtual(M.chain, x, 0, 0, 0, fh * 8, null, false);
    feats(v);
    group(M.chain, fh);
    return Array.prototype.slice.call(p);
  }

  function predict(M, x) {
    check(x);
    var c = M.compiled || (M.compiled = prepare(M));
    chain(M.chain, x);
    return {
      six: mean(six, direct(M, M.six, c.six, x, false), x.innings > 0 && x.runs_needed <= 6),
      over: mean(over, direct(M, M.over, c.over, x, true)),
      sixRuns: runsOnly(six),
      overRuns: runsOnly(over)
    };
  }

  var Six = { predict: predict, ball: ball, GROUPS: GROUPS, columns: NAMES.slice() };
  if (typeof module !== "undefined" && module.exports) module.exports = Six;
  else root.Six = Six;
})(this);
