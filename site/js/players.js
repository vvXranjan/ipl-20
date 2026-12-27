import { $, h, s, load, loadMeta, chart, scale, path, fmt, showTip, hideTip, fail, ok, TEAMS } from "./lib.js";
import { look, pair, marks } from "./look.js";

let COL = ["#c01f3a", "#0a7a72"], LOOK = {};
const q = new URLSearchParams(location.search);
let YEARS, P, MU, A, B, mode = q.get("m") === "bowl" ? "bowl" : "bat", redraws = [];
const sum = (o, i) => Object.values(o).reduce((a, r) => a + r[i], 0);
const f1 = v => v == null || !isFinite(v) ? "–" : v.toFixed(1), sign = v => `${v > 0 ? "+" : ""}${fmt(Math.round(v))}`, sg1 = v => `${v > 0 ? "+" : ""}${v.toFixed(1)}`;

const DEF = {
  bat: [["Innings", 0, fmt, 1], ["Runs", 1, fmt, 1], ["Average", t => t[1] / t[3], f1, 1], ["Strike rate", t => 100 * t[1] / t[2], f1, 1], ["Balls per six", t => t[2] / t[5], f1, -1], ["True runs", 6, sign, 1], ["Win value", 7, sg1, 1]],
  bowl: [["Innings", 0, fmt, 1], ["Wickets", 3, fmt, 1], ["Economy", t => 6 * t[2] / t[1], f1, -1], ["Strike rate", t => t[1] / t[3], f1, -1], ["Dot balls", t => 100 * t[4] / t[1], v => isFinite(v) ? `${Math.round(v)}%` : "–", 1], ["Runs saved", 5, sign, 1], ["Win value", 7, sg1, 1]] };
const NOTE = { bat: "True runs compares each ball with the average for that over and season. Win value of 1.0 is worth one whole win.", bowl: "Bowling strike rate is balls per wicket. Runs saved compares each ball with the average for that over and season." };

function combo(node, title, get, set) {
  const id = node.id, input = h("input", { type: "search", id: `${id}-i`, role: "combobox", autocomplete: "off", "aria-expanded": "false", "aria-controls": `${id}-l` }), ul = h("ul", { id: `${id}-l`, role: "listbox", hidden: true });
  let items = [], k = 0;
  const close = () => { ul.hidden = true; input.setAttribute("aria-expanded", "false"); input.value = get().n; };
  const choose = p => { set(p); close(); input.blur(); };
  const paint = () => { ul.replaceChildren(...(items.length ? items.map((p, i) => h("li", { role: "option", id: `${id}-${i}`, "aria-selected": String(i === k), onpointerdown: e => { e.preventDefault(); choose(p); } }, `${p.n}  (${p.t.join(", ")})`)) : [h("li", null, "No player by that name. Try a surname.")])); items.length && input.setAttribute("aria-activedescendant", `${id}-${k}`); };
  const search = () => { const t = input.value.trim().toLowerCase().split(/\s+/); items = P.filter(p => t.every(w => p.n.toLowerCase().includes(w))).slice(0, 12); k = 0; ul.hidden = false; input.setAttribute("aria-expanded", "true"); paint(); };
  input.addEventListener("focus", () => { input.value = ""; search(); }); input.addEventListener("input", search); input.addEventListener("blur", close);
  input.addEventListener("keydown", e => { const d = { ArrowDown: 1, ArrowUp: -1 }[e.key]; if (d) { e.preventDefault(); k = (k + d + items.length) % (items.length || 1); paint(); ul.children[k]?.scrollIntoView({ block: "nearest" }); } else if (e.key === "Enter" && items[k]) choose(items[k]); else if (e.key === "Escape") { e.preventDefault(); input.blur(); } });
  node.append(h("label", { for: `${id}-i` }, title), input, h("small"), ul); return close;
}

const total = p => (Object.values(p[mode])[0] || Array(8).fill(0)).map((_, i) => sum(p[mode], i));
const versus = (bat, bowl) => MU.find(m => m[0] === P.indexOf(bat) && m[1] === P.indexOf(bowl));
const duel = (bat, bowl) => { const m = versus(bat, bowl); return m && `${bat.n} has ${m[3]} runs from ${m[2]} balls against ${bowl.n}, out ${m[4]} time${m[4] === 1 ? "" : "s"}, with ${m[5]} six${m[5] === 1 ? "" : "es"}.`; };

function matchups(node, p) {
  const i = P.indexOf(p), rows = MU.filter(m => m[mode === "bat" ? 0 : 1] === i).sort((a, b) => b[2] - a[2]).slice(0, 8), other = m => P[m[mode === "bat" ? 1 : 0]];
  node.replaceChildren(h("h3", null, `${p.n}: most-faced ${mode === "bat" ? "bowlers" : "batters"}`),
    rows.length ? h("table", { style: "margin-top:10px" }, h("thead", null, h("tr", null, h("th", null, mode === "bat" ? "Bowler" : "Batter"), ["Balls", "Runs", "Outs", "SR"].map(t => h("th", { class: "num" }, t)))), h("tbody", null, rows.map(m => h("tr", null, h("td", null, h("button", { class: "link", onclick: () => { p === A ? B = other(m) : A = other(m); update(); } }, other(m).n)), [m[2], m[3], m[4], Math.round(100 * m[3] / m[2])].map(v => h("td", { class: "num" }, v)))))) : h("p", { class: "note" }, `No ${mode === "bat" ? "bowler" : "batter"} has met ${p.n} for 12 balls or more.`),
    p.like.length ? h("p", { style: "margin-top:20px" }, `${p.lk === "bat" ? "Bats" : "Bowls"} like `, p.like.map((j, n) => [n ? ", " : "", h("button", { class: "link", onclick: () => { p === A ? B = P[j] : A = P[j]; mode = p.lk; update(); } }, P[j].n)])) : "");
}

function career(W) {
  const H = 300, k = mode === "bat" ? 1 : 3, v = [A, B].map(p => p[mode]), max = Math.max(...v.flatMap(o => Object.values(o).map(r => r[k])), 1), step = (W - 34) / YEARS.length, y = scale(0, max * 1.05, H - 26, 8), root = s("svg", { viewBox: `0 0 ${W} ${H}`, height: H, role: "img", "aria-label": "Season totals for both players" });
  const g = mode === "bat" ? (max > 500 ? 250 : 100) : (max > 12 ? 10 : 5); for (let t = 0; t <= max; t += g) root.append(s("line", { x1: 34, x2: W, y1: y(t), y2: y(t), stroke: "#eee3e5" }), s("text", { x: 0, y: y(t) + 4 }, t));
  for (let i = 0; i < YEARS.length; i++) { const yr = YEARS[i], x0 = 34 + i * step, w = Math.max(1.5, Math.min(12, step / 2 - 2));
    if (i % 3 === 0) root.append(s("text", { x: x0 + step / 2, y: H - 6, "text-anchor": "middle" }, `’${String(yr).slice(2)}`));
    v.forEach((o, j) => { const r = o[yr]; if (r) root.append(s("rect", { x: x0 + step / 2 + (j ? 1 : -w - 1), y: y(r[k]), width: w, height: Math.max(1, y(0) - y(r[k])), rx: 2, fill: COL[j] })); });
    root.append(s("rect", { x: x0, y: 0, width: step, height: H - 24, fill: "transparent", onpointermove: e => showTip(e.clientX, e.clientY, String(yr), ...[A, B].map((p, j) => `${p.n}: ${v[j][yr] ? `${v[j][yr][k]} ${mode === "bat" ? "runs" : "wickets"}` : "did not " + mode}`)), onpointerleave: hideTip })); }
  return root;
}
function phase(W) {
  const H = 300, key = mode === "bat" ? "bo" : "wo", rate = r => r[0] >= 12 ? (mode === "bat" ? 100 : 6) * r[1] / r[0] : null, v = [A, B].map(p => (p[key] || []).map(rate)), flat = v.flat().filter(z => z != null);
  if (!flat.length) return h("p", { class: "note" }, `Neither player has enough ${mode === "bat" ? "balls faced" : "balls bowled"} to chart.`);
  const lo = Math.min(...flat) * .92, hi = Math.max(...flat) * 1.04, x = scale(0, 19, 40, W - 6), y = scale(lo, hi, H - 26, 8), root = s("svg", { viewBox: `0 0 ${W} ${H}`, height: H, role: "img", "aria-label": "Rate by over of the innings for both players" });
  const g = mode === "bat" ? 50 : 2; for (let t = Math.ceil(lo / g) * g; t <= hi; t += g) root.append(s("line", { x1: 40, x2: W, y1: y(t), y2: y(t), stroke: "#eee3e5" }), s("text", { x: 0, y: y(t) + 4 }, t));
  [1, 6, 10, 15, 20].forEach(o => root.append(s("text", { x: x(o - 1), y: H - 6, "text-anchor": "middle" }, o)));
  v.forEach((r, j) => { let seg = []; const flush = () => { if (seg.length > 1) root.append(s("path", { d: path(seg), fill: "none", stroke: COL[j], "stroke-width": 2.5, "stroke-dasharray": j ? "7 3" : null })); seg = []; };
    r.forEach((z, i) => z == null ? flush() : seg.push([x(i), y(z)])); flush(); r.forEach((z, i) => z != null && root.append(s("circle", { cx: x(i), cy: y(z), r: 4, fill: COL[j], stroke: "#fbf8f8", "stroke-width": 1.5 }))); });
  for (let i = 0; i < 20; i++) root.append(s("rect", { x: x(i) - W / 44, y: 0, width: W / 22, height: H - 24, fill: "transparent", onpointermove: e => showTip(e.clientX, e.clientY, `Over ${i + 1}`, ...[A, B].map((p, j) => `${p.n}: ${v[j][i] == null ? "under 12 balls" : f1(v[j][i])}`)), onpointerleave: hideTip }));
  return root;
}

let closers = [];
function update() {
  history.replaceState(null, "", `?a=${A.id}&b=${B.id}&m=${mode}`);
  closers.forEach(c => c());
  // each player wears the colours of the team they played most innings for
  const [a, b] = [LOOK[A.c], LOOK[B.c]]; COL = marks(a, b);
  pair(a, b).forEach(([bg, ink], j) => { const box = $(j ? "#cb" : "#ca"); box.style.cssText = `background:${bg};color:${ink}`; box.querySelector("small").textContent = `Mostly ${TEAMS[(j ? B : A).c]}`; });
  document.querySelectorAll("#mode button").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.m === mode)));
  const ta = total(A), tb = total(B), get = (d, t) => typeof d === "function" ? d(t) : t[d];
  $("#stats").replaceChildren(h("div", { class: "who" }, h("b", null, A.n), h("b", null, B.n)), ...DEF[mode].flatMap(([n, d, f, dir], i) => { const a = ta[0] ? get(d, ta) : NaN, b = tb[0] ? get(d, tb) : NaN, w = i ? Math.sign(a - b) * dir : 0; return [h("b", { class: w > 0 && "win" }, isNaN(a) ? "–" : f(a)), h("span", { class: "lab" }, n), h("b", { class: w < 0 && "win" }, isNaN(b) ? "–" : f(b))]; }));
  $("#statnote").textContent = NOTE[mode];
  const duels = [duel(A, B), duel(B, A)].filter(Boolean); $("#h2h").textContent = duels.join(" ") || (A === B ? "Pick two different players to compare them." : `${A.n} and ${B.n} have not faced each other for 12 balls or more.`);
  $("#t1").textContent = mode === "bat" ? "Runs by season" : "Wickets by season"; $("#t2").textContent = mode === "bat" ? "Strike rate by over of the innings" : "Economy by over of the innings";
  for (const k of ["#key1", "#key2"]) $(k).replaceChildren(...[A, B].map((p, j) => h("span", null, h("i", { style: `background:${j && k === "#key2" ? `repeating-linear-gradient(90deg,${COL[j]} 0 7px,transparent 7px 10px)` : COL[j]}` }), p.n)));
  matchups($("#la"), A); matchups($("#lb"), B); redraws.forEach(r => r());
}

(async () => {
try {
  const meta = await loadMeta(); YEARS = meta.seasons; LOOK = look(meta);
  [P, MU] = await Promise.all([load("players.json"), load("matchups.json")]);
  const find = (id, n) => P.find(p => p.id === id) || P.find(p => p.n === n);
  const top = i => [...P].sort((a, b) => sum(b[mode], mode === "bat" ? 1 : 3) - sum(a[mode], mode === "bat" ? 1 : 3))[i];
  A = find(q.get("a"), mode === "bowl" ? "SP Narine" : "V Kohli") || top(0); B = find(q.get("b"), mode === "bowl" ? "JJ Bumrah" : "CH Gayle") || top(1); if (A === B) B = P.find(p => p !== A);
  closers = [combo($("#ca"), "First player", () => A, p => { A = p; update(); }), combo($("#cb"), "Second player", () => B, p => { B = p; update(); })];
  document.querySelectorAll("#mode button").forEach(b => b.addEventListener("click", () => { mode = b.dataset.m; update(); }));
  redraws = [chart($("#career"), career), chart($("#phase"), phase)]; update();
  ok();
} catch (e) { fail(e); }
})();
