import { $, h, s, load, loadMatches, loadMeta, TEAMS, chart, scale, path, fmt, pct, day, score, result, showTip, hideTip, fail, ok, part, reveal, calm } from "./lib.js";
import { look, mix } from "./look.js";

let LOOK = {};
const dot = t => LOOK[t] && h("i", { class: "dot", style: `background:${LOOK[t][0]}` });

const open = id => location.href = `match.html?id=${id}`;
const say = (e, ...l) => showTip(e.clientX, e.clientY, ...l);
const line = m => [`${m.t1} ${score(m.scores[0])} v ${m.t2}${m.scores[1] ? " " + score(m.scores[1]) : ""}`, `${day(m.date)}, ${m.city}`, result(m)];

function live(d, byId, node) {
  const table = (head, rows) => h("div", { class: "scroll" }, h("table", null, h("thead", null, h("tr", null, head.map((t, i) => h("th", { class: i && "num" }, t)))), h("tbody", null, rows.map(r => h("tr", null, r.map((v, i) => h("td", { class: i && "num" }, v)))))));
  const who = (r, m) => [h("a", { href: `players.html?a=${encodeURIComponent(r[0])}&m=${m}` }, r[1]), fmt(r[2])];
  node.append(h("section", { class: "band" }, h("div", { class: "in" }, h("h2", null, `IPL ${d.y} so far`),
    h("p", { class: "lede" }, `${d.matches} match${d.matches === 1 ? "" : "es"} in. New results are added daily, once Cricsheet publishes them.`),
    h("div", { class: "two", style: "margin-top:34px" },
      h("div", null, h("h3", null, "League table"), table(["Team", "Won", "Lost", "N/R", "Points"], d.table.map(r => [h("span", null, dot(r[0]), h("a", { href: `team.html?t=${r[0]}` }, TEAMS[r[0]])), ...r.slice(1)])), h("p", { class: "note" }, "League matches only. Teams level on points are listed by wins, not by net run rate.")),
      h("div", null, h("h3", null, "Latest results"), h("div", { class: "latest" }, d.latest.map(id => byId[id]).map(m => h("a", { href: `match.html?id=${m.id}` }, h("b", null, m.won || "N/R"), h("span", null, line(m)[0], h("small", null, `${m.stage ? m.stage + ", " : ""}${day(m.date)}. ${result(m)}`))))))),
    h("div", { class: "two", style: "margin-top:44px" }, h("div", null, h("h3", null, "Most runs"), table(["Batter", "Runs"], d.runs.map(r => who(r, "bat")))), h("div", null, h("h3", null, "Most wickets"), table(["Bowler", "Wickets"], d.wkts.map(r => who(r, "bowl"))))))));
}

function tapestry(bytes, matches, years, active) {
  const N = matches.length, canvas = $("#tap canvas"), cursor = $("#tap .cursor"), ctx = canvas.getContext("2d");
  const kinds = [["Sixes", 5, "#fff6ef"], ["Every outcome", null], ["Fours", 4, "#f0806f"], ["Wickets", 6, "#58e6d2"], ["Dot balls", 1, "#b5485a"]];
  const base = ["#430b17", "#571221", "#741d2e", "#8f2a3b", "#e26f60", "#fff6ef", "#58e6d2"];
  const rgb = c => [1, 3, 5].map(i => parseInt(c.slice(i, i + 2), 16));
  // cols: the matches on show. Picking a team keeps only its matches, lit where it batted, in its own colours.
  let now = 5, team = "", cols = matches.map((_, i) => i);
  const paint = only => {
    now = only; const n = cols.length, img = ctx.createImageData(n, 240), [field, ink] = team ? LOOK[team] : [];
    const shade = team ? [0, .1, .16, .22, .5, 1].map(t => mix(ink, field, t)).concat(ink === "#ffffff" ? "#58e6d2" : "#0a5f59") : base;
    const quiet = i => team ? mix(ink, field, .07) : ["", "#4a0d1a", "#4f0f1d", "#53111f", "#5a1322", "#5a1322", "#4a0d1a"][i];
    const pal = shade.map((c, i) => rgb(only == null || i === 0 ? c : i === only ? (team ? ink : kinds.find(k => k[1] === only)[2]) : quiet(i)));
    cols.forEach((m, x) => { for (let b = 0; b < 240; b++) {
      const c = pal[team && matches[m][b < 120 ? "t1" : "t2"] !== team ? 0 : bytes[m * 240 + b]], o = (b * n + x) * 4;
      img.data[o] = c[0]; img.data[o + 1] = c[1]; img.data[o + 2] = c[2]; img.data[o + 3] = 255;
    } });
    canvas.width = n; ctx.putImageData(img, 0, 0);
  };
  paint(5);
  const chips = kinds.map(([t, k, c], i) => h("button", { "aria-pressed": String(!i), onclick: e => {
    chips.forEach(x => x.setAttribute("aria-pressed", String(x === e.currentTarget))); paint(k);
  } }, c && h("i", { style: `background:${c}` }), t));
  $("#filters").append(...chips);
  const strip = $("#only"), order = Object.keys(LOOK).sort((a, b) => active.includes(b) - active.includes(a));
  strip.append(...["", ...order].map(t => h("button", { "data-t": t, "aria-pressed": String(!t), "aria-label": t ? TEAMS[t] : "All teams", title: TEAMS[t], style: t && `background:${LOOK[t][0]};color:${LOOK[t][1]}`, onclick: e => choose(t, e.currentTarget) }, t || "All")));
  let at = N - 1;
  const label = () => {
    const n = cols.length, every = Math.ceil(years.length / 7);
    $("#years").replaceChildren(...years.map((y, i) => {
      const own = cols.map((m, x) => +matches[m].date.slice(0, 4) === y ? x : -1).filter(x => x >= 0);
      if (own.length < n / years.length / 3) return "";      // no room for a label until the season is under way
      return h("span", { style: `left:${(own[0] + own.length / 2) / n * 100}%`, class: i % every && "hide-s" }, innerWidth < 1000 || years.length > 22 ? `’${String(y).slice(2)}` : y);
    }));
  };
  const intro = $(".hero .top p").textContent;
  const choose = (t, me) => {
    for (const b of strip.children) b.setAttribute("aria-pressed", String(b === me));
    strip.scrollTo({ left: me.offsetLeft - strip.offsetLeft - (strip.clientWidth - me.offsetWidth) / 2, behavior: calm.matches ? "instant" : "smooth" });
    team = t; cols = matches.map((m, i) => !team || m.t1 === team || m.t2 === team ? i : -1).filter(i => i >= 0); at = cols.length - 1;
    const hero = $(".hero"), [f, ink] = team ? LOOK[team] : [], set = { "--field": f, "--hot": ink, "--rose": team && mix(ink, f, .82), "--aqua": ink };
    for (const n of [hero, $("#nav")]) for (const [k, v] of Object.entries(set)) team ? n.style.setProperty(k, v) : n.style.removeProperty(k);
    hero.classList.toggle("own", !!team); $(".hero .top p").textContent = team ? `Each column is one of the ${cols.length} matches ${TEAMS[team]} played, oldest on the left. Balls are marked only where they batted: first innings in the top half, chases below.` : intro;
    hideTip(); paint(now); label();
  };
  label();
  const show = (i, y) => { const n = cols.length; at = Math.max(0, Math.min(n - 1, i)); const r = canvas.getBoundingClientRect(); cursor.style.left = `${(at + .5) / n * 100}%`; showTip(r.left + (at + .5) / n * r.width, y ?? r.top + 60, ...line(matches[cols[at]])); };
  const index = e => { const r = canvas.getBoundingClientRect(); return Math.max(0, Math.min(cols.length - 1, Math.floor((e.clientX - r.left) / r.width * cols.length))); };
  let keyed = false;      // moving by keyboard: the note follows the picture when the page scrolls, where a pointer's note would close
  addEventListener("scroll", () => keyed && show(at), { passive: true });
  canvas.addEventListener("pointermove", e => { keyed = false; show(index(e), e.clientY); });
  canvas.addEventListener("pointerleave", () => keyed || hideTip()); canvas.addEventListener("blur", () => { keyed = false; hideTip(); });
  canvas.addEventListener("click", e => open(matches[cols[index(e)]].id));
  canvas.addEventListener("keydown", e => {
    const d = { ArrowLeft: -1, ArrowRight: 1 }[e.key];
    if (d) { e.preventDefault(); keyed = true; show(at + d * (e.shiftKey ? 20 : 1)); } else if (e.key === "Enter") open(matches[cols[at]].id);
  });
}

function heat(seasons) {
  const all = seasons.flatMap(x => x.overs), lo = Math.min(...all), hi = Math.max(...all);
  const stops = [[250, 236, 236], [224, 128, 134], [160, 27, 52], [74, 9, 26]];
  const color = v => { const t = (v - lo) / (hi - lo) * 3, i = Math.min(2, Math.floor(t)), f = t - i; return `rgb(${stops[i].map((c, k) => Math.round(c + (stops[i + 1][k] - c) * f))})`; };
  const first = seasons[0].overs, cells = {};
  const pick = (y, o) => {
    const v = seasons.find(x => x.y === y).overs[o];
    const near = first.reduce((b, x, i) => Math.abs(x - v) < Math.abs(first[b] - v) ? i : b, 0);
    document.querySelectorAll(".heat .same,.heat .pick").forEach(c => { c.className = ""; });
    cells[`${y}-${o}`].className = "pick";
    if (y !== 2008) cells[`2008-${near}`].className = "same";
    $("#heatnote").textContent = y === 2008 ? `Over ${o + 1} in 2008 went for ${v.toFixed(1)}.`
      : v > Math.max(...first) + .15 ? `Over ${o + 1} in ${y} went for ${v.toFixed(1)}. No over in 2008 averaged that much.`
      : `Over ${o + 1} in ${y} went for ${v.toFixed(1)}. The closest match in 2008 is over ${near + 1}, at ${first[near].toFixed(1)}.`;
  };
  $("#heat").append(
    h("colgroup", null, h("col"), h("col", { span: 20 })),
    h("thead", null, h("tr", null, h("td"), first.map((_, i) => h("th", { scope: "col" }, i + 1)))),
    h("tbody", null, seasons.map(x => h("tr", null, h("th", { scope: "row" }, x.y), x.overs.map((v, o) =>
      cells[`${x.y}-${o}`] = h("td", { style: `background:${color(v)}`, onpointerenter: () => pick(x.y, o), onclick: () => pick(x.y, o) }, v.toFixed(1)))))));
  pick(seasons[seasons.length - 1].y, 1);
}

function totals(seasons, matches) {
  const n = seasons.length, end = seasons[n - 1];
  matches = matches.filter(m => +m.date.slice(0, 4) <= end.y);
  const pts = matches.filter(m => m.maxBalls === 120 && !m.res.includes("D/L") && m.res !== "No result").map((m, i) => ({ m, y: +m.date.slice(0, 4), v: m.scores[0][0], j: ((i * 0.618) % 1) - .5, w: m.won === m.t1 && !m.res.startsWith("Tied") }));
  chart($("#totals"), W => {
    const H = W < 600 ? 380 : 500, L = 34, step = (W - L) / n, y = scale(40, 295, H - 30, 8), x = p => L + (p.y - 2008 + .5 + p.j * .68) * step, r = W < 600 ? 1.9 : 3.2;
    const root = s("svg", { viewBox: `0 0 ${W} ${H}`, height: H, role: "img", "aria-label": `First-innings totals by season. The median was ${seasons[0].median} in 2008 and ${end.median} in ${end.y}.` });
    for (const v of [50, 100, 150, 200, 250]) root.append(s("line", { x1: L, x2: W, y1: y(v), y2: y(v), stroke: v === 200 ? "#b79aa0" : "#eee3e5" }), s("text", { x: 0, y: y(v) + 4 }, v));
    root.append(...pts.map(p => s("circle", { cx: x(p), cy: y(p.v), r, fill: p.w ? "#c01f3a" : "#c9b4b8", "fill-opacity": .85 })));
    seasons.forEach((q, i) => {
      const a = L + i * step + step * .08, b = L + (i + 1) * step - step * .08;
      root.append(s("line", { x1: a, x2: b, y1: y(q.median), y2: y(q.median), stroke: "#fbf8f8", "stroke-width": 7 }), s("line", { x1: a, x2: b, y1: y(q.median), y2: y(q.median), stroke: "#260a11", "stroke-width": 3.5 }));
      if (W > 760 || i % 3 === 0) root.append(s("text", { x: (a + b) / 2, y: H - 6, "text-anchor": "middle" }, W < 600 ? `’${String(q.y).slice(2)}` : q.y));
      if (i === 0 || i === n - 1) root.append(s("text", { x: (a + b) / 2, y: y(q.median) - 8, "text-anchor": "middle", class: "strong", style: "font-size:16px;paint-order:stroke;stroke:#fbf8f8;stroke-width:5px" }, q.median));
    });
    const ix = L + 15 * step; root.append(s("line", { x1: ix, x2: ix, y1: 4, y2: H - 28, stroke: "#260a11", "stroke-dasharray": "2 4" }), s("text", { x: ix - 8, y: 16, "text-anchor": "end", class: "strong" }, "Impact Player rule"));
    const near = e => { const b = root.getBoundingClientRect(), px = (e.clientX - b.left) * W / b.width, py = (e.clientY - b.top) * H / b.height; let best, d = 18 ** 2; for (const p of pts) { const q = (x(p) - px) ** 2 + (y(p.v) - py) ** 2; if (q < d) { d = q; best = p; } } return best; };
    root.addEventListener("pointermove", e => { const p = near(e); root.style.cursor = p ? "pointer" : ""; p ? say(e, ...line(p.m)) : hideTip(); });
    root.addEventListener("pointerleave", hideTip); root.addEventListener("click", e => { const p = near(e); p && open(p.m.id); });
    return root;
  });
}

function settle(seasons) {
  chart($("#settle"), W => {
    const H = 420, L = 38, R = 48, x = scale(0, 5, L, W - R), y = scale(80, 195, H - 46, 10), root = s("svg", { viewBox: `0 0 ${W} ${H}`, height: H, role: "img", "aria-label": "Strike rate by balls already faced, one line per season." });
    for (const v of [100, 125, 150, 175]) root.append(s("line", { x1: L, x2: W - R, y1: y(v), y2: y(v), stroke: "#eee3e5" }), s("text", { x: 0, y: y(v) + 4 }, v));
    ["1–5", "6–10", "11–15", "16–20", "21–25", "26–30"].forEach((t, i) => root.append(s("text", { x: x(i), y: H - 22, "text-anchor": "middle" }, t)));
    root.append(s("text", { x: (L + W - R) / 2, y: H - 2, "text-anchor": "middle" }, "Balls faced in the innings"));
    seasons.forEach(q => {
      const p = q.settle.slice(0, 6).map((v, i) => [x(i), y(v)]), key = q === seasons[seasons.length - 1] ? "#c01f3a" : q.y === 2008 ? "#260a11" : null;
      root.append(s("path", { d: path(p), fill: "none", stroke: key || "#dccbce", "stroke-width": key ? 3.5 : 1.5, "stroke-linejoin": "round" }),
        s("path", { d: path(p), fill: "none", stroke: "transparent", "stroke-width": 12, onpointermove: e => say(e, `${q.y}`, `First five balls: strike rate ${q.settle[0]}`, `Balls 26 to 30: ${q.settle[5]}`), onpointerleave: hideTip }));
      if (key) root.append(s("text", { x: W - R + 8, y: p[5][1] + 5, class: "strong", style: "font-size:15px" }, q.y));
    });
    return root;
  });
}

function calculator(bytes, seasons) {
  const v = k => +$(`#c-${k}`).value;
  const bars = seasons.map(q => h("div", null, h("b"), h("i"), h("small", null, `’${String(q.y).slice(2)}`)));
  $("#calcbars").append(...bars);
  const run = () => {
    const target = v("target"), balls = v("overs") * 6, wickets = v("wkts"), sc = $("#c-score");
    sc.max = target - 1; sc.disabled = !balls; if (!balls) sc.value = 0;
    if (!balls) $("#c-wkts").value = 0; $("#c-wkts").disabled = !balls;
    const now = +sc.value, w = balls ? wickets : 0;
    $("#o-target").textContent = target; $("#o-overs").textContent = v("overs"); $("#o-score").textContent = now; $("#o-wkts").textContent = w;
    const p = seasons.map((_, i) => bytes[((i * 20 + balls / 6) * 10 + w) * 280 + target - now - 1] / 250);
    bars.forEach((b, i) => { b.children[0].textContent = Math.round(p[i] * 100); b.children[1].style.height = `${Math.max(.5, p[i] * 86)}%`; });
    $("#calcline").textContent = `${target - now} needed from ${120 - balls} balls, ${10 - w} wicket${w === 9 ? "" : "s"} left: ${pct(p[0])} in 2008, ${pct(p[p.length - 1])} in ${seasons[seasons.length - 1].y}`;
  };
  ["target", "overs", "score", "wkts"].forEach(k => $(`#c-${k}`).addEventListener("input", run)); run();
}

function value(players) {
  const sum = (o, i) => Object.values(o).reduce((a, r) => a + r[i], 0);
  const sets = {
    bat: { x: 1, y: 6, min: 1000, xl: "Career runs", yl: "true runs" },
    bowl: { x: 3, y: 5, min: 50, xl: "Career wickets", yl: "runs saved" } };
  let mode = "bat";
  const redraw = chart($("#value"), W => {
    const c = sets[mode], H = W < 600 ? 430 : 540, L = 44;
    const d = players.map(p => ({ p, x: sum(p[mode], c.x), y: sum(p[mode], c.y) })).filter(q => q.x >= c.min);
    const xm = Math.max(...d.map(q => q.x)), ys = d.map(q => q.y), x = scale(c.min, xm, L + 12, W - 34), y = scale(Math.min(...ys) - 40, Math.max(...ys) + 60, H - 40, 8);
    const root = s("svg", { viewBox: `0 0 ${W} ${H}`, height: H, role: "img", "aria-label": `${c.xl} against ${c.yl} for ${d.length} players` });
    for (let v = Math.ceil(Math.min(...ys) / 250) * 250; v < Math.max(...ys) + 60; v += 250) root.append(s("line", { x1: L, x2: W, y1: y(v), y2: y(v), stroke: v ? "#eee3e5" : "#260a11" }), s("text", { x: 0, y: y(v) + 4 }, v > 0 ? `+${fmt(v)}` : v));
    const stepx = mode === "bat" ? 2000 : 50; for (let v = stepx; v <= xm; v += stepx) root.append(s("text", { x: x(v), y: H - 18, "text-anchor": "middle" }, fmt(v)));
    root.append(s("text", { x: W, y: H, "text-anchor": "end" }, c.xl), s("text", { x: W, y: y(0) - 7, "text-anchor": "end" }, "Average for those overs"));
    // Name the extremes: the biggest careers, the most valuable and the least.
    const byX = [...d].sort((a, b) => b.x - a.x), byY = [...d].sort((a, b) => b.y - a.y), named = [...new Set([...byY.slice(0, 7), ...byX.slice(0, 7), ...byY.slice(-2)])];
    const boxes = named.map(q => [x(q.x) - 7, y(q.y) - 7, x(q.x) + 7, y(q.y) + 7]);
    d.forEach(q => { const key = named.includes(q); root.append(s("circle", { cx: x(q.x), cy: y(q.y), r: key ? 6 : 4.5, fill: key ? "#c01f3a" : "#cbb3b8", stroke: "#fbf8f8", "stroke-width": 1.5 })); });
    named.forEach(q => {
      const w = q.p.n.length * 8.2, end = x(q.x) + w + 14 > W, X = end ? x(q.x) - 11 : x(q.x) + 11;
      for (const dy of [5, -12, 22]) {
        const b = [end ? X - w : X, y(q.y) + dy - 12, end ? X : X + w, y(q.y) + dy + 3];
        if (boxes.some(o => b[0] < o[2] && b[2] > o[0] && b[1] < o[3] && b[3] > o[1])) continue;
        boxes.push(b); root.append(s("text", { x: X, y: y(q.y) + dy, "text-anchor": end ? "end" : "start", class: "strong", style: "font-size:14px;paint-order:stroke;stroke:#fbf8f8;stroke-width:4px" }, q.p.n)); break;
      }
    });
    const near = e => { const b = root.getBoundingClientRect(), px = (e.clientX - b.left) * W / b.width, py = (e.clientY - b.top) * H / b.height; let o, m = 26 ** 2; for (const q of d) { const k = (x(q.x) - px) ** 2 + (y(q.y) - py) ** 2; if (k < m) { m = k; o = q; } } return o; };
    root.addEventListener("pointermove", e => { const q = near(e); root.style.cursor = q ? "pointer" : ""; q ? say(e, q.p.n, `${fmt(q.x)} ${mode === "bat" ? "runs" : "wickets"}`, `${q.y > 0 ? "+" : ""}${fmt(Math.round(q.y))} ${c.yl}`) : hideTip(); });
    root.addEventListener("pointerleave", hideTip); root.addEventListener("click", e => { const q = near(e); q && (location.href = `players.html?a=${q.p.id}&m=${mode}`); });
    return root;
  });
  document.querySelectorAll("#valmode button").forEach(b => b.addEventListener("click", () => { mode = b.dataset.m; document.querySelectorAll("#valmode button").forEach(z => z.setAttribute("aria-pressed", String(z === b))); redraw(); }));
}

function toss(t) {
  const rows = [["Won the toss", t.all], ["Chose to field", t.field], ["Chose to bat", t.bat]];
  chart($("#toss"), W => {
    const H = 300, x = scale(38, 62, 0, W), root = s("svg", { viewBox: `0 0 ${W} ${H}`, height: H, role: "img", "aria-label": "Win rate with 95% intervals" });
    for (const v of [40, 45, 50, 55, 60]) root.append(s("line", { x1: x(v), x2: x(v), y1: 10, y2: H - 28, stroke: v === 50 ? "#260a11" : "#eee3e5" }), s("text", { x: x(v), y: H - 8, "text-anchor": "middle" }, `${v}%`));
    rows.forEach(([n, r], i) => { const y = 62 + i * 82; root.append(
      s("text", { x: Math.min(x(r.lo), W - 160), y: y - 20, class: "strong", style: "font-size:16px;paint-order:stroke;stroke:#fbf8f8;stroke-width:6px" }, `${n}: ${r.p}%`),
      s("line", { x1: x(r.lo), x2: x(r.hi), y1: y, y2: y, stroke: "#e2a6ae", "stroke-width": 12, "stroke-linecap": "round" }),
      s("circle", { cx: x(r.p), cy: y, r: 8, fill: "#c01f3a", stroke: "#fbf8f8", "stroke-width": 2 }),
      s("text", { x: x(r.lo), y: y + 26, style: "paint-order:stroke;stroke:#fbf8f8;stroke-width:5px" }, `${fmt(r.k)} wins in ${fmt(r.n)}`)); });
    return root;
  });
}

function comebacks(story, byId) {
  $("#backs").append(...story.comebacks.map(id => {
    const m = byId[id], pts = story.comebackLines[id], spark = h("div"), low = m.low;
    const a = h("a", { href: `match.html?id=${id}` }, h("span", { class: "big" }, `${(low * 100).toFixed(1)}%`), h("h3", null, `${m.won} beat ${m.won === m.t1 ? m.t2 : m.t1} ${m.res}`),
      h("p", null, `${day(m.date)}. ${m.t1} ${score(m.scores[0])}, ${m.t2} ${score(m.scores[1])}`), spark);
    chart(spark, W => { const x = scale(0, pts.length - 1, 0, W), y = scale(0, 100, 96, 4), i = pts.indexOf(Math.min(...pts));
      return s("svg", { viewBox: `0 0 ${W} 100`, height: 100, "aria-hidden": true }, s("line", { x1: 0, x2: W, y1: y(50), y2: y(50), stroke: "#dccbce" }), s("path", { d: path(pts.map((v, k) => [x(k), y(v)])), fill: "none", stroke: LOOK[m.won][2], "stroke-width": 2.5, "stroke-linejoin": "round" }), s("circle", { cx: x(i), cy: y(pts[i]), r: 5.5, fill: "#260a11" })); });
    return a;
  }));
}

function forecast(story) {
  const f = story.forecast, d = story.seasons;
  chart($("#forecast"), W => {
    const H = 430, L = 36, next = f.y, past = d.filter(q => q.done), end = past[past.length - 1], now = d.find(q => q.y === next), all = [...d.map(q => q.first), f.lo, f.hi], x = scale(2008, next, L + 6, W - 40), y = scale(Math.min(140, ...all), Math.max(210, ...all) + 10, H - 32, 10), root = s("svg", { viewBox: `0 0 ${W} ${H}`, height: H, role: "img", "aria-label": `Average first-innings total by season, with a ${next} forecast of ${f.mid}, range ${f.lo} to ${f.hi}` });
    for (const v of [150, 170, 190, 210]) root.append(s("line", { x1: L, x2: W, y1: y(v), y2: y(v), stroke: "#6d1d2d" }), s("text", { x: 0, y: y(v) + 4 }, v));
    for (const v of [2008, 2014, 2020, next].concat(next - 2026 >= 6 ? [2026] : [])) root.append(s("text", { x: x(v), y: H - 6, "text-anchor": "middle", class: v === next && "strong" }, v));
    root.append(...[s("line", { x1: x(next), x2: x(next), y1: y(f.lo), y2: y(f.hi), stroke: "#58e6d2", "stroke-opacity": .4, "stroke-width": 20, "stroke-linecap": "round" }),
      s("line", { x1: x(end.y), y1: y(end.first), x2: x(next), y2: y(f.mid), stroke: "#58e6d2", "stroke-width": 2.5, "stroke-dasharray": "4 4" }),
      s("path", { d: path(past.map(q => [x(q.y), y(q.first)])), fill: "none", stroke: "#fff3ec", "stroke-width": 3, "stroke-linejoin": "round" }),
      ...d.map(q => s("circle", { cx: x(q.y), cy: y(q.first), r: 5, fill: "#fff3ec", stroke: "#430b17", "stroke-width": 2 })),
      ...d.map(q => s("circle", { cx: x(q.y), cy: y(q.first), r: 15, fill: "transparent", onpointermove: e => say(e, String(q.y), `Average first innings: ${q.first}`), onpointerleave: hideTip })),
      now ? null : s("circle", { cx: x(next), cy: y(f.mid), r: 7, fill: "#58e6d2" }), s("text", { x: x(next), y: y(f.hi) - 20, "text-anchor": "middle", class: "strong", style: "font-size:24px" }, f.mid)].filter(Boolean));
    return root;
  });
}

function champions(d) {
  $("#champs").append(h("thead", null, h("tr", null, ["Season", "Champion", "Beat", "Most runs", "Most wickets"].map((t, i) => h("th", { class: i === 2 && "hide-s" }, t)), h("th", { class: "num hide-s" }, "Median 1st inns"), h("th", { class: "num hide-s" }, "Sixes"), h("th", { class: "num hide-s" }, "200s"))),
    h("tbody", null, [...d].reverse().map(q => h("tr", null, h("td", null, h("a", { href: `match.html?id=${q.final}` }, q.y)), h("td", null, dot(q.champion), q.championName || (q.done ? "None" : "In progress")), h("td", { class: "hide-s" }, q.runnerup || "–"),
      h("td", null, `${q.cap[0]}, ${q.cap[1]}`), h("td", null, `${q.wkts[0]}, ${q.wkts[1]}`), h("td", { class: "num hide-s" }, q.median), h("td", { class: "num hide-s" }, fmt(q.sixes)), h("td", { class: "num hide-s" }, q.n200)))));
}

(async () => {
try {
  const [meta, story, matches, tap] = await Promise.all([loadMeta(), load("story.json"), loadMatches(), load("tapestry.bin")]);
  LOOK = look(meta);
  const byId = Object.fromEntries(matches.map(m => [m.id, m]));
  [() => tapestry(new Uint8Array(tap), matches, meta.seasons, meta.active), () => story.live && live(story.live, byId, $("#live")), () => heat(story.seasons), () => totals(story.seasons, matches), () => settle(story.seasons), () => toss(story.toss),
    () => comebacks(story, byId), () => forecast(story), () => champions(story.seasons), () => reveal($("#settle"), $("#forecast"), $("#totals"), ...[...document.querySelectorAll("#backs a")].map(a => a.lastElementChild))].forEach(part);
  const [chase, players] = await Promise.all([load("chase.bin"), load("players.json")]);
  part(() => calculator(new Uint8Array(chase), story.seasons)); part(() => value(players));
  ok();
} catch (e) { fail(e); }
})();
