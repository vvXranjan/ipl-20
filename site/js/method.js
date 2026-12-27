import { $, h, s, load, chart, scale, path, fmt, pct, day, showTip, hideTip, fail, ok, part } from "./lib.js";

/** How a model frozen before a season is doing in it. The rules are in frozen/README.md. */
function scorecard(c) {
  const n = c.graded, few = n < 10, S = c.score, gap = n && S.sim.all - S.logit.all, left = c.played - n, f3 = v => v.toFixed(3);
  const verdict = !n ? (c.done ? "No match could be graded" : "No matches graded yet")
    : few ? `${n} match${n === 1 ? "" : "es"} graded, too few to judge`
    : c.lead[1] < 0 ? (c.done ? "It beat logistic regression" : "Ahead of logistic regression so far")
    : c.lead[0] > 0 ? (c.done ? "It lost to logistic regression" : "Behind logistic regression so far")
    : `${gap < 0 ? "Slightly ahead of" : gap > 0 ? "Slightly behind" : "Level with"} logistic regression${c.done ? "" : " so far"}, and it could be chance`;
  const cells = (tag, r) => h("tr", null, r.map((v, i) => h(tag, { class: i && "num" }, v)));
  const table = (head, rows) => h("div", { class: "scroll", style: "margin-top:24px" }, h("table", null, h("thead", null, cells("th", head)), h("tbody", null, rows.map(r => cells("td", r)))));
  const R = c.rival, names = { sim: "Ball by ball", ...(R && { rival: "Challenger" }), logit: "Logistic regression", constant: "Constant guess" }, ci = v => v.map(x => (x > 0 ? "+" : "") + x.toFixed(4)).join(" to ");
  const edge = R && n && S.rival.all - S.sim.all, duel = !R || few ? null : R.lead[1] < 0 ? `The challenger ${c.done ? "beat" : "is ahead of"} this model.` : R.lead[0] > 0 ? `The challenger ${c.done ? "lost to" : "is behind"} this model.` : `The challenger ${c.done ? "finished" : "is"} ${edge < 0 ? "slightly ahead of" : edge > 0 ? "slightly behind" : "level with"} this model, and it could be chance.`;
  return h("section", { class: "band", style: "padding-top:0" }, h("div", { class: "in" },
    h("h2", null, `The ${c.y} scorecard`),
    h("p", { class: "lede" }, `This model was frozen on ${day(c.frozen)}, before IPL ${c.y} began, along with two simpler ones. Each match with a normal result grades ${R ? "them all" : "all three"}, and the outcome stays here whether it is good or bad.`),
    R ? h("p", { style: "margin-top:16px" }, h("b", null, "The challenger"), h("span", null, ` is a second design, frozen on ${day(R.frozen)}. It learned from ${fmt(R.learned)} matches in the IPL, other T20 leagues and internationals, and it also knows the players, the venue and team form. It did better in other leagues but not on past IPL seasons, so this season puts them side by side.`)) : null,
    h("h3", { class: "verdict", style: "margin-top:30px" }, verdict),
    n ? table(["Log loss, lower is better", "Both innings", "First innings", "Chase"], Object.keys(names).map(k => [k === "sim" ? h("b", null, names[k]) : names[k], f3(S[k].all), f3(S[k].first), f3(S[k].chase)])) : null,
    n && !few ? h("p", { class: "note" }, `Difference from logistic regression: ${gap > 0 ? "+" : ""}${gap.toFixed(4)}, 95% interval ${ci(c.lead)}. Below zero favours this model.`) : null,
    duel ? h("p", { class: "note" }, h("b", null, duel), h("span", null, ` Difference: ${edge > 0 ? "+" : ""}${edge.toFixed(4)}, 95% interval ${ci(R.lead)}. Below zero favours the challenger.`)) : null,
    h("p", { class: "note" }, n ? `${n} of ${c.played} matches graded.${left ? " The rest had no winner in normal play or were decided by D/L." : ""} ` : c.played ? "The matches so far had no winner in normal play or were decided by D/L. " : c.done ? "" : "Grading starts with the first match. ",
      h("a", { href: `https://github.com/vvXranjan/ipl-20/tree/main/frozen` }, `The rules and the frozen model${R ? "s" : ""}`), h("span", null, `, fingerprint ${c.id.slice(0, 12)}${R ? `, challenger ${R.id.slice(0, 12)}` : ""}.`)),
    n ? h("details", null, h("summary", null, "Every graded match"), table(["Match", "Winner", "Odds on the winner at the break", "This model", "Logistic regression", ...(R ? ["Challenger"] : [])],
      c.rows.slice().reverse().map(([id, date, a, b, won, p, , x, y, z]) => [h("a", { href: `match.html?id=${encodeURIComponent(id)}` }, `${a} v ${b}, ${day(date)}`), won, pct(p), f3(x), f3(y), ...(R ? [f3(z)] : [])])),
      h("p", { class: "note" }, `The last ${R ? "three" : "two"} columns are each match's log loss. The break is the moment before the chase begins.`)) : null));
}

(async () => {
try {
  const { metrics } = await load("story.json"), COL = ["#c01f3a", "#0a7a72"], lab = ["First innings", "Chase"];
  $("#calkey").append(...lab.map((t, i) => h("span", null, h("i", { style: `background:${COL[i]}` }), t)));
  chart($("#cal"), W => {
    const H = Math.min(W, 500), x = scale(0, 1, 44, W - 10), y = scale(0, 1, H - 44, 10), root = s("svg", { viewBox: `0 0 ${W} ${H}`, height: H, role: "img", "aria-label": "Predicted against actual win rate. Points on the diagonal are perfectly calibrated." });
    for (const v of [0, .25, .5, .75, 1]) root.append(s("line", { x1: 44, x2: W - 10, y1: y(v), y2: y(v), stroke: "#eee3e5" }), s("text", { x: 0, y: y(v) + 4 }, `${v * 100}%`), s("text", { x: x(v), y: H - 24, "text-anchor": "middle" }, `${v * 100}%`));
    root.append(s("text", { x: W / 2, y: H - 2, "text-anchor": "middle" }, "What the model said"), s("line", { x1: x(0), y1: y(0), x2: x(1), y2: y(1), stroke: "#260a11", "stroke-dasharray": "3 5" }), s("text", { x: x(.04), y: 24, class: "strong" }, "Up: how often they won"));
    [0, 1].forEach(i => { const c = metrics[i].sim.cal; root.append(s("path", { d: path(c.map(p => [x(p[0]), y(p[1])])), fill: "none", stroke: COL[i], "stroke-width": 2.5 }), ...c.map(p => s("circle", { cx: x(p[0]), cy: y(p[1]), r: 6, fill: COL[i], stroke: "#fbf8f8", "stroke-width": 2, onpointermove: e => showTip(e.clientX, e.clientY, lab[i], `Said ${Math.round(p[0] * 100)}%, won ${Math.round(p[1] * 100)}%`, `${fmt(p[2])} balls`), onpointerleave: hideTip }))); });
    return root;
  });
  const nm = { sim: "Ball by ball (used here)", sim_free: "Ball by ball, no 60-match rule", logit: "Logistic regression", gbm: "Boosted trees", constant: "Constant guess" };
  $("#metrics").append(h("thead", null, h("tr", null, h("th", null, "Model"), h("th", null, "Phase"), ["Log loss", "Brier score", "Calibration gap", "Accuracy"].map(t => h("th", { class: "num" }, t)))),
    h("tbody", null, [0, 1].flatMap(i => Object.keys(nm).map(k => { const r = metrics[i][k]; return h("tr", null, h("td", null, k === "sim" ? h("b", null, nm[k]) : nm[k]), h("td", null, lab[i]), [r.logloss.toFixed(3), r.brier.toFixed(3), `${(r.ece * 100).toFixed(1)} pts`, `${Math.round(r.acc * 100)}%`].map(v => h("td", { class: "num" }, v))); }))));
  const cards = await load("scorecard.json").catch(() => null);     // the rest of the page does not depend on it
  part(() => $("#scorecard").append(...(cards ? cards.map(scorecard) : [h("p", { class: "note in" }, "The season scorecard could not be loaded. Please reload the page.")])));
  ok();
} catch (e) { fail(e); }
})();
