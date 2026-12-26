import { $, h, s, load, chart, scale, path, fmt, showTip, hideTip, fail, ok } from "./lib.js";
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
  const [a, b] = [0, 1].map(i => metrics[i].sim.vsLogit), real = v => v[2] < 0;
  $("#margin").textContent = `Against ${fmt(metrics[1].sim.matches)} matches, the ball-by-ball model has the lowest log loss in both innings. ` + (real(a) && real(b) ? "Its lead over logistic regression holds up when matches are resampled."
    : real(b) ? "Its lead over logistic regression holds up when matches are resampled for chases, but for first innings it could be chance." : "But its lead over plain logistic regression is small enough to be chance. The case for it is that it also gives sensible odds in rare situations.");
  ok();
} catch (e) { fail(e); }
})();
