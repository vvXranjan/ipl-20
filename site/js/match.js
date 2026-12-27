import { $, h, s, load, loadMatches, loadMeta, TEAMS, chart, scale, path, pct, day, score, overs, result, fail, ok } from "./lib.js";
import { look, pair, marks, mix } from "./look.js";

let LOOK, SIDE, speed = 110, matches, M, balls, names, at = 0, timer, redraw = () => {}, token = 0;
const year = m => +m.date.slice(0, 4);

/** Score of the innings in progress after ball i. */
function tally() {
  let st = [[0, 0, 0], [0, 0, 0]];
  return balls.map(b => { const t = st[b[0]]; t[0] += b[5]; t[1] += b[7] && b[7] !== "retired hurt" ? 1 : 0; t[2] += b[6] ? 0 : 1; return [[...st[0]], [...st[1]]]; });
}
let run = [], drawn = false;
const afterWp = i => { const b = balls[i + 1]; if (b) return b[9]; return balls[i][9] == null ? null : M.res.startsWith("Tied") ? 500 : M.won === M.t1 ? 1000 : 0; };
const wp0 = () => balls[0][9] != null;
const who = i => names[i]?.[1] ?? "";
function describe(i) {
  const b = balls[i], bat = who(b[2]), bowl = who(b[3]);
  if (b[7]) return `${who(b[8])} ${b[7] === "caught and bowled" ? "caught and bowled" : b[7]}. ${bowl} bowling`;
  const extra = b[5] - b[4], tag = b[6] === 1 ? "wide" : b[6] === 2 ? "no-ball" : extra ? "extras" : "";
  const what = tag ? `${b[5]} (${tag}${b[4] ? `, ${b[4]} off the bat` : ""})` : b[4] === 6 ? "SIX" : b[4] === 4 ? "FOUR" : b[4] ? `${b[4]} run${b[4] > 1 ? "s" : ""}` : "no run";
  return `${bowl} to ${bat}: ${what}`;
}
const label = b => b[7] ? "W" : b[6] === 1 ? "wd" : b[6] === 2 ? "nb" : b[5] || "·";
const tone = b => b[7] ? "bw" : b[4] === 6 ? "b6" : b[4] === 4 ? "b4" : b[5] ? "b1" : "b0";

function seek(i) {
  at = Math.max(0, Math.min(balls.length - 1, i));
  const st = run[at], b = balls[at], wp = afterWp(at), end = at === balls.length - 1;
  $("#sides").replaceChildren(...[0, 1].map(k => h("div", { style: `background:${SIDE[k][0]};color:${SIDE[k][1]}`, class: k === b[0] && !end && "in-play" }, h("span", null, h("span", { class: "full" }, TEAMS[k ? M.t2 : M.t1]), h("span", { class: "code" }, k ? M.t2 : M.t1)), h("span", { class: "big" }, k && !b[0] ? "–" : score(st[k])),
    h("span", null, h("span", { class: "bit" }, k && !b[0] ? "yet to bat" : `${overs(st[k][2])} overs`), wp == null ? "" : [h("span", { class: "sep" }, " · "), h("span", { class: "bit" }, `${pct((k ? 1000 - wp : wp) / 1000)} to win`)]))));
  $("#tug").hidden = wp == null; if (wp != null) $("#tug").firstChild.style.width = `${wp / 10}%`;
  const need = b[0] && M.target ? M.target - st[1][0] : 0;
  $("#now").textContent = end ? `${result(M)}. ${M.pom ? `Player of the match: ${M.pom}.` : ""}` : `${b[1]}.${balls.slice(0, at + 1).filter(z => z[0] === b[0] && z[1] === b[1] && !z[6]).length}  ${describe(at)}${need > 0 ? `. ${need} needed from ${M.maxBalls - st[1][2]}` : ""}`;
  $("#scrub").value = at; $("#scrub").setAttribute("aria-valuetext", $("#now").textContent);
  document.querySelectorAll("#ribbon button").forEach((n, k) => { n.classList.toggle("future", k > at); k === at ? n.setAttribute("aria-current", "true") : n.removeAttribute("aria-current"); });
  if (!timer) $("#play").textContent = end ? "Replay" : "Play";
  redraw();
}
/** A big word over the chart for a six, a four or a wicket. */
function flash() {
  const b = balls[at], word = b[7] && b[7] !== "retired hurt" ? "OUT" : b[4] === 6 ? "SIX" : b[4] === 4 ? "FOUR" : "", [bg, ink] = word === "OUT" ? ["#fff3ec", "#260a11"] : SIDE[b[0]];
  $("#flash").replaceChildren(...(word ? [h("b", { style: `background:${bg};color:${ink}` }, word)] : []));
  return word;
}
/** The next ball that took a wicket or moved the odds by eight points. */
function jump() {
  stop(); const from = at === balls.length - 1 ? -1 : at, big = (b, i) => i > from && (b[7] || (b[9] == null ? b[4] === 6 : Math.abs(afterWp(i) - b[9]) >= 80)), i = balls.findIndex(big);
  seek(i < 0 ? balls.length - 1 : i); flash(); stop();
}
function stop() { clearTimeout(timer); timer = null; $("#play").textContent = at === balls?.length - 1 ? "Replay" : "Play"; }
function play() {
  if (timer) return stop();
  if (at === balls.length - 1) seek(0);
  $("#play").textContent = "Pause";
  const step = () => { seek(at + 1); const w = flash(); if (at === balls.length - 1) return stop(); timer = setTimeout(step, speed * (w === "FOUR" ? 2 : w ? 5 : 1)); };
  timer = setTimeout(step, speed);
}

function curve(W) {
  const H = W < 600 ? 220 : 280, root = s("svg", { viewBox: `0 0 ${W} ${H}`, height: H, role: "img", "aria-label": `Win probability through the match, ${M.t1} at the top and ${M.t2} at the bottom` });
  if (balls[0][9] == null) return s("svg", { viewBox: `0 0 ${W} 60`, height: 60 }, s("text", { x: 0, y: 34 }, "No win curve: the model does not cover this result type."));
  const n = balls.length, x = scale(0, n, 44, W), y = scale(0, 1000, H - 24, 10), pts = [balls[0][9], ...balls.map((_, i) => afterWp(i))].map((v, i) => [x(i), y(v)]), cut = balls.findIndex(b => b[0]);
  const area = (p, edge) => path([[p[0][0], y(edge)], ...p, [p[p.length - 1][0], y(edge)]]) + "Z", seen = pts.slice(0, at + 2);
  for (const [p, o] of [[pts, .3], [seen, 1]]) root.append(s("path", { d: area(p, 0), fill: SIDE[0][0], "fill-opacity": o }), s("path", { d: area(p, 1000), fill: SIDE[1][0], "fill-opacity": o }));
  root.append(s("line", { x1: 44, x2: W, y1: y(500), y2: y(500), stroke: "#fff3ec", "stroke-opacity": .35 }), s("text", { x: 0, y: 20, class: "strong" }, M.t1), s("text", { x: 0, y: H - 24, class: "strong" }, M.t2), s("text", { x: 0, y: y(500) + 4 }, "50%"),
    s("line", { x1: x(cut), x2: x(cut), y1: 6, y2: H - 20, stroke: "#fff3ec", "stroke-opacity": .6, "stroke-dasharray": "3 4" }), s("text", { x: x(cut) - 6, y: H - 4, "text-anchor": "end" }, "First innings"), s("text", { x: x(cut) + 6, y: H - 4 }, "Chase"),
    s("path", { d: path(pts), fill: "none", stroke: "#fff3ec", "stroke-opacity": .45, "stroke-width": 1.5 }), ...[["#1d1216", 6], ["#fff3ec", 3]].map(([c, w]) => s("path", { d: path(seen), fill: "none", stroke: c, "stroke-width": w, "stroke-linejoin": "round" })),
    ...balls.map((b, i) => b[7] && i <= at ? s("circle", { cx: pts[i + 1][0], cy: pts[i + 1][1], r: 4.5, fill: "#fff3ec", stroke: "#1d1216", "stroke-width": 2.5 }) : null).filter(Boolean),
    s("circle", { cx: pts[at + 1][0], cy: pts[at + 1][1], r: 8, fill: "#fff3ec", stroke: "#1d1216", "stroke-width": 3 }));
  root.style.cursor = "crosshair"; root.style.touchAction = "pan-y";
  const go = e => { const b = root.getBoundingClientRect(); stop(); seek(Math.round(((e.clientX - b.left) * W / b.width - 44) / (W - 44) * n) - 1); };
  root.addEventListener("pointerdown", go);
  return root;
}

async function show(id, push) {
  const mine = ++token, m = matches.find(z => z.id === id) || matches[matches.length - 1];
  const shard = await load(`balls-${year(m)}.json`); if (mine !== token) return;
  clearTimeout(timer); timer = null; $("#flash").replaceChildren();
  ok(); M = m; balls = shard[m.id].b; names = shard[m.id].p; run = tally(); SIDE = pair(LOOK[m.t1], LOOK[m.t2]);
  [...$("#tug").children].forEach((n, k) => { n.style.background = SIDE[k][0]; });
  if (push) history.replaceState(null, "", `?id=${m.id}`);
  document.title = `${m.t1} v ${m.t2}, ${day(m.date)} | Season Twenty`;
  $("#scrub").max = balls.length - 1;
  $("#meta").textContent = `${m.stage ? m.stage + ", " : ""}${day(m.date)}, ${m.venue}, ${m.city}. ${TEAMS[m.toss]} won the toss and chose to ${m.tossDec}.${m.res.includes("D/L") ? " Rain-affected." : ""}${wp0() ? ` The colour below the line is ${m.t1}’s share of the odds, the colour above it ${m.t2}’s. Dots are wickets.` : ""}`;
  let k = 0;
  $("#ribbon").replaceChildren(...[0, 1].filter(z => balls.some(b => b[0] === z)).map(z => {
    const by = []; balls.forEach(b => { if (b[0] === z) (by[b[1]] = by[b[1]] || []).push(b); });
    const [own, ink] = SIDE[z ? 1 : 0];
    return h("div", { style: `--six:${own};--sixink:${ink};--four:${mix(own, "#ffffff", .42)};--one:${mix(own, "#ffffff", .17)}` }, h("h3", null, `${TEAMS[z ? m.t2 : m.t1]} innings`), h("div", { class: "row" }, by.filter(Boolean).map(o => h("div", { class: "over" }, o.map(b => { const i = k++; return h("button", { class: tone(b), title: describe(i), "aria-label": `Over ${b[1] + 1}: ${describe(i)}`, onclick: () => { stop(); seek(i); } }, label(b)); })))));
  }));
  const wp = balls[0][9] != null;
  $("#swingh").hidden = !wp;
  $("#swings").replaceChildren(...(wp ? balls.map((b, i) => ({ i, d: afterWp(i) - b[9] })).sort((a, b) => Math.abs(b.d) - Math.abs(a.d)).slice(0, 5).map(({ i, d }) =>
    h("button", { onclick: () => { stop(); seek(i); $("#sides").scrollIntoView({ block: "center" }); } }, h("b", { style: `color:${marks(LOOK[m.t1], LOOK[m.t2])[d > 0 ? 0 : 1]}` }, `+${Math.round(Math.abs(d) / 10)}`), h("span", null, `${describe(i)}. Points of win probability to ${d > 0 ? m.t1 : m.t2}, ${balls[i][0] ? "chase" : "first innings"}, over ${balls[i][1] + 1}.`))) : []));
  at = balls.length - 1;
  if (!drawn) { drawn = true; redraw = chart($("#curve"), curve); }
  seek(at); stop(); mark();
}
const mark = () => document.querySelectorAll("#list button").forEach(b => b.dataset.id === M?.id ? b.setAttribute("aria-current", "true") : b.removeAttribute("aria-current"));

function list() {
  const y = $("#season").value, t = $("#team").value, o = $("#sort").value;
  let r = matches.filter(m => (y === "all" || year(m) === +y) && (t === "all" || m.t1 === t || m.t2 === t));
  if (o === "swing") r = r.filter(m => m.swing != null).sort((a, b) => b.swing - a.swing);
  if (o === "low") r = r.filter(m => m.low != null).sort((a, b) => a.low - b.low);
  const n = r.length; r = r.slice(0, 120);
  $("#list").replaceChildren(...(n ? r.map(m => h("button", { "data-id": m.id, onclick: () => show(m.id, true).catch(fail) }, h("i", { class: "flag", style: `background:linear-gradient(${pair(LOOK[m.t1], LOOK[m.t2]).map(c => `${c[0]} 50%`)})` }), `${m.t1} ${score(m.scores[0])} v ${m.t2}${m.scores[1] ? " " + score(m.scores[1]) : ""}`, h("small", null, `${m.stage ? m.stage + ", " : ""}${day(m.date)}. ${o === "low" ? `Came back from ${(m.low * 100).toFixed(1)}%` : result(m)}`))) : [h("p", { class: "note" }, "These two filters have no matches in common.")]),
    n > 120 ? h("p", { class: "note" }, `Showing 120 of ${n}. Pick a season or team to narrow it.`) : "");
  mark();
}

(async () => {
try {
  matches = await loadMatches();
  const meta = await loadMeta(), { seasons, live, teams } = meta; LOOK = look(meta);
  const last = seasons[seasons.length - 1];
  const id = new URLSearchParams(location.search).get("id") || (live ? matches[matches.length - 1].id : "1359487"), m = matches.find(z => z.id === id);
  $("#season").append(h("option", { value: "all" }, "All seasons"), ...[...seasons].reverse().map(y => h("option", null, y)));
  $("#team").append(h("option", { value: "all" }, "All teams"), ...Object.keys(TEAMS).filter(k => teams[k]).map(k => h("option", { value: k }, TEAMS[k])));
  $("#season").value = m ? year(m) : last;
  ["season", "team", "sort"].forEach(k => $(`#${k}`).addEventListener("change", list));
  $("#play").addEventListener("click", play); $("#scrub").addEventListener("input", e => { stop(); seek(+e.target.value); });
  $("#big").addEventListener("click", jump);
  document.querySelectorAll("#speed button").forEach(b => b.addEventListener("click", () => { speed = +b.dataset.ms; document.querySelectorAll("#speed button").forEach(z => z.setAttribute("aria-pressed", String(z === b))); }));
  addEventListener("keydown", e => { const d = { ArrowLeft: -1, ArrowRight: 1 }[e.key]; if (d && balls && !e.target.closest?.("input,select,button,a")) { e.preventDefault(); stop(); seek(at + d); flash(); } });
  list(); await show(id, false);
  $("#list [aria-current]") && ($("#list").scrollTop = $("#list [aria-current]").offsetTop - $("#list").offsetTop - 60);
  ok();
} catch (e) { fail(e); }
})();
