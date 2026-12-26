import { $, h, s, load, loadMatches, loadMeta, TEAMS, chart, scale, path, fmt, day, score, result, showTip, hideTip, fail, ok } from "./lib.js";

// field, ink on it, and a mark colour that stays readable on the pale sections
const OWN = {
  CSK: ["#f7c600", "#1b1703", "#966c00"], MI: ["#04386b", "#ffffff", "#0b5aa8"], KKR: ["#351c5c", "#ffffff", "#5a359a"],
  RCB: ["#b5121b", "#ffffff", "#c4161f"], RR: ["#a8175f", "#ffffff", "#c61f72"], SRH: ["#ea6a24", "#200a02", "#bf420c"],
  GT: ["#16263f", "#ffffff", "#2b4a77"], DC: ["#17479e", "#ffffff", "#1d52b5"], PBKS: ["#7d0f2b", "#ffffff", "#a3183d"], LSG: ["#086478", "#ffffff", "#0a7087"],
  DCH: ["#3c4a5c", "#ffffff", "#4d6078"], RPS: ["#5b2a86", "#ffffff", "#6d389c"], GL: ["#a83c06", "#ffffff", "#b84208"], PWI: ["#256b7d", "#ffffff", "#256b7d"], KTK: ["#6a3d00", "#ffffff", "#804a00"],
};
// A team that joins later gets the next of these until it is given its own.
const SPARE = [["#1d5c3a", "#ffffff", "#24744a"], ["#4b4453", "#ffffff", "#6a6076"], ["#7a4a12", "#ffffff", "#8f5716"], ["#1f4e6b", "#ffffff", "#286488"]];
let LOOK = {}, ACTIVE = [], LAST, LIVE;
const NOTE = {
  CSK: "Suspended for 2016 and 2017.", RR: "Suspended for 2016 and 2017.", DC: "Played as Delhi Daredevils until 2018.", PBKS: "Played as Kings XI Punjab until 2020.",
  RCB: "Spelled Bangalore until 2023.", GT: "Joined in 2022.", LSG: "Joined in 2022.", SRH: "Joined in 2013, when Deccan Chargers left. They are separate franchises.",
  DCH: "Played from 2008 to 2012.", PWI: "Played from 2011 to 2013.", KTK: "Played one season, 2011.", GL: "Filled in for the two suspended teams in 2016 and 2017.", RPS: "Filled in for the two suspended teams in 2016 and 2017.",
};
const year = m => +m.date.slice(0, 4), opp = (m, t) => m.t1 === t ? m.t2 : m.t1, link = m => `match.html?id=${m.id}`;
const plural = (n, w) => `${n} ${w}${n === 1 ? "" : "s"}`, share = r => r.w + r.l ? r.w / (r.w + r.l) : 0;
const tally = (ms, t) => ({ n: ms.length, w: ms.filter(m => m.won === t).length, l: ms.filter(m => m.won && m.won !== t).length });
const mix = (a, b, t) => `rgb(${[1, 3, 5].map(i => Math.round(parseInt(a.slice(i, i + 2), 16) * t + parseInt(b.slice(i, i + 2), 16) * (1 - t)))})`;
let ALL;

function profile(t) {
  const ms = ALL.filter(m => m.t1 === t || m.t2 === t), seasons = {};
  ms.forEach(m => (seasons[year(m)] = seasons[year(m)] || []).push(m));
  const finish = Object.fromEntries(Object.entries(seasons).map(([y, x]) => { const f = x.find(m => m.stage === "Final"); return [y, f ? (f.won === t ? "Champions" : "Runners-up") : x.some(m => m.stage) ? "Playoffs" : +y === LIVE ? "In progress" : "League stage"]; }));
  let c = 0; const line = [];
  Object.entries(seasons).forEach(([y, x]) => x.forEach((m, j) => { c += m.won === t ? 1 : m.won ? -1 : 0; line.push({ m, x: +y + (j + 1) / x.length * .92, v: c }); }));
  return { t, ms, seasons, finish, line, rec: tally(ms, t), titles: Object.keys(finish).filter(y => finish[y] === "Champions") };
}

/** Cumulative wins minus losses. Gaps between seasons stay flat; missed seasons are dashed. */
function fortune(p, W, H, y, col, big) {
  const L = big ? 38 : 0, x = scale(2008, LAST + 1, L, W - (big ? 10 : 0)), root = s("svg", { viewBox: `0 0 ${W} ${H}`, height: H, role: "img", "aria-label": `${TEAMS[p.t]}: wins minus losses over time, now ${p.line[p.line.length - 1].v}` });
  if (big) for (let v = Math.ceil(y.lo / 10) * 10; v <= y.hi; v += 10) v && root.append(s("line", { x1: L, x2: W, y1: y(v), y2: y(v), stroke: col, "stroke-opacity": .16 }), s("text", { x: 0, y: y(v) + 4 }, v > 0 ? `+${v}` : `−${-v}`));
  root.append(s("line", { x1: L, x2: W, y1: y(0), y2: y(0), stroke: col, "stroke-opacity": big ? .6 : .3 }));
  if (big) { root.append(s("text", { x: 0, y: y(0) + 4 }, "Even")); for (let v = 2008; v <= LAST; v += W < 600 ? 6 : 3) root.append(s("text", { x: x(v + .5), y: H - 4, "text-anchor": "middle" }, v)); }
  let prev = null, seg = [];
  const flush = () => { if (seg.length) root.append(s("path", { d: path(seg), fill: "none", stroke: col, "stroke-width": big ? 3 : 2, "stroke-linejoin": "round", "stroke-linecap": "round" })); seg = []; };
  Object.entries(p.seasons).forEach(([yr]) => {
    const pts = p.line.filter(q => Math.floor(q.x) === +yr), from = prev ? prev.v : 0;
    if (prev && +yr - Math.floor(prev.x) > 1) { flush(); root.append(s("path", { d: path([[x(prev.x), y(from)], [x(+yr), y(from)]]), stroke: col, "stroke-width": 2, "stroke-dasharray": "2 6", fill: "none" })); }
    seg.push([x(+yr), y(from)], ...pts.map(q => [x(q.x), y(q.v)])); prev = pts[pts.length - 1];
  }); flush();
  p.titles.forEach(yr => { const q = p.line.find(z => z.m.stage === "Final" && year(z.m) === +yr); root.append(s("circle", { cx: x(q.x), cy: y(q.v), r: big ? 8 : 4.5, fill: col, stroke: "var(--ground)", "stroke-width": big ? 3 : 2 })); });
  if (big) p.titles.forEach(yr => { const q = p.line.find(z => z.m.stage === "Final" && year(z.m) === +yr); root.append(s("text", { x: x(q.x) - 4, y: y(q.v) - 14, "text-anchor": "end", class: "strong", style: "font-size:15px;paint-order:stroke;stroke:var(--ground);stroke-width:5px" }, W < 600 ? `’${yr.slice(2)}` : yr)); });
  if (big) {
    const dot = s("circle", { r: 5, fill: col, opacity: 0 }); root.append(dot); let at;
    root.addEventListener("pointermove", e => { const b = root.getBoundingClientRect(), px = (e.clientX - b.left) * W / b.width; at = p.line.reduce((a, q) => Math.abs(x(q.x) - px) < Math.abs(x(a.x) - px) ? q : a); dot.setAttribute("cx", x(at.x)); dot.setAttribute("cy", y(at.v)); dot.setAttribute("opacity", 1); showTip(b.left + x(at.x) * b.width / W, b.top + y(at.v), `${at.v > 0 ? "+" : ""}${at.v} after this match`, `${at.m.t1} v ${at.m.t2}, ${day(at.m.date)}`, result(at.m)); });
    root.addEventListener("pointerleave", () => { hideTip(); dot.setAttribute("opacity", 0); }); root.addEventListener("click", () => at && (location.href = link(at.m))); root.style.cursor = "pointer";
  }
  return root;
}
const yscale = (lo, hi, H, pad) => Object.assign(scale(lo, hi, H - pad, 26), { lo, hi });

function overview() {
  const ps = Object.keys(LOOK).map(profile), v = ps.flatMap(p => p.line.map(q => q.v)), lo = Math.min(...v), hi = Math.max(...v);
  const card = p => { const box = h("div"), a = h("a", { href: `team.html?t=${p.t}`, class: "tcard", style: `background:${LOOK[p.t][0]};color:${LOOK[p.t][1]};--ground:${LOOK[p.t][0]}` }, h("h3", null, TEAMS[p.t]), h("p", null, `${p.titles.length ? plural(p.titles.length, "title") + ". " : ""}Won ${p.rec.w} of ${p.rec.n}`), box);
    chart(box, W => fortune(p, W, 130, yscale(lo, hi, 130, 6), LOOK[p.t][1])); return a; };
  const by = (a, b) => b.titles.length - a.titles.length || share(b.rec) - share(a.rec);
  $("#view").append(h("section", { class: "band", style: "padding-top:clamp(26px,3.4vw,52px)" }, h("div", { class: "in" }, h("h1", null, "Every franchise and how it fared"),
    h("p", { class: "lede" }, `Each line adds one for a win and takes one away for a loss, from 2008 to ${LAST}, all on the same scale. Dots mark titles. Pick a team to open its page.`),
    h("div", { class: "tgrid" }, ps.filter(p => ACTIVE.includes(p.t)).sort(by).map(card)), h("h2", { style: "margin:72px 0 0" }, "No longer playing"), h("div", { class: "tgrid" }, ps.filter(p => !ACTIVE.includes(p.t)).sort(by).map(card)))));
}

const METRIC = { bat: [["Runs", 3], ["True runs", 6], ["Win value", 7]], bowl: [["Wickets", 3], ["Runs saved", 6], ["Win value", 7]] };
function players(kind, rows) {
  const list = h("div", { class: "rank" }), M = METRIC[kind];
  const draw = k => { const c = M[k][1], top = rows.filter(r => r[c] > 0).sort((a, b) => b[c] - a[c]).slice(0, 8), max = top[0]?.[c] || 1;
    list.replaceChildren(...top.map(r => h("a", { href: `players.html?a=${r[0]}&m=${kind}` }, h("span", null, r[1]), h("b", null, k === 2 ? `+${r[c].toFixed(1)}` : k ? `+${fmt(Math.round(r[c]))}` : fmt(r[c])), h("i", { style: `width:${r[c] / max * 100}%` }),
      h("small", null, kind === "bat" ? `${r[2] + " innings"}, strike rate ${r[4] ? Math.round(100 * r[3] / r[4]) : "–"}` : `${`${r[2]} match${r[2] === 1 ? "" : "es"}`}, economy ${(6 * r[5] / r[4]).toFixed(1)}`)))); };
  const chips = M.map(([n], k) => h("button", { "aria-pressed": String(!k), onclick: () => { chips.forEach((b, j) => b.setAttribute("aria-pressed", String(j === k))); draw(k); } }, n));
  draw(0);
  return h("div", null, h("h3", null, kind === "bat" ? "Batters" : "Bowlers"), h("div", { class: "chips", role: "group", "aria-label": `Rank ${kind === "bat" ? "batters" : "bowlers"} by`, style: "margin:14px 0 8px" }, chips), list);
}

function rivalries(p, data) {
  const rows = Object.keys(LOOK).map(o => ({ o, ms: p.ms.filter(m => opp(m, p.t) === o) })).filter(r => r.ms.length).map(r => ({ ...r, ...tally(r.ms, p.t) })).sort((a, b) => b.n - a.n || share(b) - share(a));
  const detail = h("div", { class: "rival", "aria-live": "polite" });
  const pick = r => {
    btns.forEach(b => b.setAttribute("aria-pressed", String(b.dataset.o === r.o)));
    const v = data.vs[r.o], best = r.ms.filter(m => m.swing != null).sort((a, b) => b.swing - a.swing)[0], ko = r.ms.filter(m => m.stage);
    detail.replaceChildren(h("h3", null, `Against ${TEAMS[r.o]}`), h("div", { class: "pair", style: "margin-top:14px" }, h("div", null, h("span", { class: "big" }, r.w), h("span", null, "won")), h("div", null, h("span", { class: "big", style: "color:var(--mute)" }, r.l), h("span", null, `lost${r.n - r.w - r.l ? `, ${r.n - r.w - r.l} no result` : ""}`))),
      h("p", { style: "margin-top:22px" }, [v?.bat && `Most runs: ${v.bat[0]}, ${fmt(v.bat[2])}.`, v?.bowl && `Most wickets: ${v.bowl[0]}, ${v.bowl[2]}.`].filter(Boolean).join(" ")),
      ko.length ? h("p", null, `Knockout meetings: ${ko.length}, ${p.t} won ${ko.filter(m => m.won === p.t).length}.`) : "",
      best ? h("p", null, "Most dramatic: ", h("a", { href: link(best) }, `${day(best.date)}, ${result(best)}`), ".") : "",
      h("h3", { style: "margin-top:26px;font-size:17px" }, "Latest meetings"),
      h("div", { class: "latest" }, r.ms.slice(-5).reverse().map(m => h("a", { href: link(m) }, h("b", { class: m.won === p.t ? "won" : "" }, m.won ? (m.won === p.t ? "Won" : "Lost") : "N/R"), h("span", null, `${m.t1} ${score(m.scores[0])} v ${m.t2}${m.scores[1] ? " " + score(m.scores[1]) : ""}`, h("small", null, `${m.stage ? m.stage + ", " : ""}${day(m.date)}`))))));
  };
  const btns = rows.map(r => h("button", { "data-o": r.o, onclick: () => pick(r) }, h("span", null, TEAMS[r.o]), h("span", { class: "track" }, h("i", { style: share(r) >= .5 ? `left:50%;width:${(share(r) - .5) * 100}%` : `right:50%;width:${(.5 - share(r)) * 100}%;background:#b9a6aa` })), h("b", null, `${r.w}–${r.l}`)));
  const enough = rows.filter(r => r.n >= 10), hard = [...enough].sort((a, b) => share(a) - share(b))[0], easy = [...enough].sort((a, b) => share(b) - share(a))[0];
  const text = enough.length > 1 ? `Best record: ${easy.w}–${easy.l} against ${TEAMS[easy.o]}. Hardest opponent: ${TEAMS[hard.o]}, ${hard.w}–${hard.l}. Only opponents met at least ten times count here.` : "Too few meetings with any opponent to call a pattern.";
  pick(rows[0]);
  return h("section", { class: "band", style: "padding-top:0" }, h("div", { class: "in" }, h("h2", null, "Rivalries"), h("p", { class: "lede" }, text), h("div", { class: "two", style: "margin-top:34px" }, h("div", { class: "foes" }, h("p", { class: "note", style: "margin:0 0 6px" }, "Bars run right for a winning record and left for a losing one."), btns), detail)));
}

function records(p) {
  const inn = p.ms.flatMap(m => m.scores.map((x, i) => ({ m, x, mine: (i ? m.t2 : m.t1) === p.t }))).filter(q => q.mine), runs = m => +(/by (\d+) run/.exec(m.res)?.[1] || 0);
  const max = (a, f) => a.reduce((b, q) => !b || f(q) > f(b) ? q : b, null), won = p.ms.filter(m => m.won === p.t), full = p.ms.filter(m => m.swing != null);
  const hi = max(inn, q => q.x[0]), lo = max(inn.filter(q => q.x[1] === 10), q => -q.x[0]), big = max(won.filter(m => runs(m) && !m.res.includes("D/L")), runs), back = max(won.filter(m => m.low != null), m => -m.low), wild = max(full, m => m.swing);
  const row = (n, v, m) => m && h("a", { href: link(m) }, h("span", { class: "big" }, v), h("h3", null, n), h("p", null, `${opp(m, p.t)}, ${day(m.date)}. ${result(m)}`));
  const grounds = Object.entries(p.ms.reduce((a, m) => ((a[m.venue] = a[m.venue] || []).push(m), a), {})).map(([v, x]) => ({ v, city: x[0].city, ...tally(x, p.t) })).sort((a, b) => b.n - a.n).slice(0, 5);
  return h("section", { class: "band", style: "padding-top:0" }, h("div", { class: "in" }, h("h2", null, "Records"), h("div", { class: "backs recs" }, row("Highest total", hi && score(hi.x), hi?.m), row("Lowest all-out total", lo?.x[0], lo?.m), row("Biggest win by runs", big && runs(big), big), row("Lowest win odds overcome", back && `${(back.low * 100).toFixed(1)}%`, back), row("Most dramatic match", wild && wild.swing.toFixed(1), wild)),
    h("p", { class: "note" }, "Drama adds up every swing in win probability; 1.0 is one full swing from certain defeat to certain victory. ", h("a", { href: "model.html" }, "How the odds work")),
    h("h2", { style: "margin-top:72px" }, "Where they play most"), h("div", { class: "scroll", style: "margin-top:20px" }, h("table", null, h("thead", null, h("tr", null, h("th", null, "Ground"), h("th", { class: "hide-s" }, "City"), ["Played", "Won", "Win rate"].map(t => h("th", { class: "num" }, t)))),
      h("tbody", null, grounds.map(g => h("tr", null, h("td", null, g.v), h("td", { class: "hide-s" }, g.city), [g.n, g.w, g.w + g.l ? `${Math.round(share(g) * 100)}%` : "–"].map(v => h("td", { class: "num" }, v)))))))));
}

function team(t, data) {
  const p = profile(t), [f, ink, col] = LOOK[t], root = document.documentElement.style, ys = Object.keys(p.seasons).map(Number), v = p.line.map(q => q.v);
  Object.entries({ "--field": f, "--hot": ink, "--ground": f, "--team": col, "--rose": mix(ink, f, .82), "--aqua": ink }).forEach(([k, x]) => root.setProperty(k, x));
  document.body.classList.add("team"); document.title = `${TEAMS[t]} | Season Twenty`;
  const pic = h("div"), sel = h("select", { id: "pick", "aria-label": "Team", onchange: e => location.href = e.target.value ? `team.html?t=${e.target.value}` : "team.html" }, h("option", { value: "" }, "All teams"), Object.keys(LOOK).map(k => h("option", { value: k, selected: k === t }, TEAMS[k])));
  const finals = Object.values(p.finish).filter(x => x === "Champions" || x === "Runners-up").length, gone = p.rec.n - p.rec.w - p.rec.l;
  const first = Math.max(2008, ys[0]), last = ACTIVE.includes(t) ? LAST : ys[ys.length - 1];
  $("#view").append(
    h("section", { class: "hero thero" }, h("div", { class: "top" }, h("h1", null, TEAMS[t]), h("div", null, sel)),
      h("div", { class: "wide" }, h("p", { class: "lede", style: "margin:0 0 22px" }, `${p.titles.length ? `Champions in ${p.titles.join(", ").replace(/, (\d+)$/, " and $1")}. ` : finals ? `${plural(finals, "final")}, no title${ACTIVE.includes(t) ? " yet" : ""}. ` : "Never reached a final. "}Won ${p.rec.w}, lost ${p.rec.l}${gone ? `, ${gone} without a result` : ""}. ${NOTE[t] || (ys[0] > 2008 ? `Joined in ${ys[0]}.` : "")}`), pic,
        h("p", { class: "note" }, "Wins minus losses after every match. Super-over wins count as wins. Pick any point to replay that match."))),
    h("section", { class: "band" }, h("div", { class: "in" }, h("h2", null, "Season by season"), h("div", { class: "yrs" }, Array.from({ length: last - first + 1 }, (_, i) => first + i).map(y => { const x = p.seasons[y]; if (!x) return h("div", { class: "off" }, h("span", null, y), h("small", null, y === LIVE ? "Yet to play" : "Did not play")); const r = tally(x, t), k = p.finish[y];
      return h("a", { href: link(x.find(m => m.stage === "Final") || x[x.length - 1]), class: k === "Champions" ? "champ" : k === "Runners-up" ? "ru" : "" }, h("span", null, y), h("b", null, `${r.w}–${r.l}`), h("small", null, k)); })), h("p", { class: "note" }, "Wins and losses, playoffs included. Each season opens its last match."))),
    h("section", { class: "band", style: "padding-top:0" }, h("div", { class: "in" }, h("h2", null, "Best players"), h("p", { class: "lede" }, "Counted only while playing for this team. Switch the ranking to see who scored or saved more than an average player would have, and who moved the odds of winning most."), h("div", { class: "two", style: "margin-top:34px" }, players("bat", data.bat), players("bowl", data.bowl)))),
    rivalries(p, data), records(p));
  chart(pic, W => { const H = W < 600 ? 300 : 380; return fortune(p, W, H, yscale(Math.min(0, ...v) - 3, Math.max(0, ...v) + 5, H, 30), ink, true); });
}

(async () => {
try {
  ALL = await loadMatches();
  const meta = await loadMeta(), codes = Object.keys(meta.teams), known = Object.keys(OWN).filter(k => codes.includes(k));
  LAST = meta.seasons[meta.seasons.length - 1]; LIVE = meta.live; ACTIVE = meta.active;
  LOOK = Object.create(null); known.forEach(k => { LOOK[k] = OWN[k]; });
  codes.filter(k => !known.includes(k)).forEach((k, i) => { LOOK[k] = SPARE[i % SPARE.length]; });
  const t = new URLSearchParams(location.search).get("t")?.toUpperCase();
  if (LOOK[t]) team(t, (await load("teams.json"))[t]); else overview();
  ok();
} catch (e) { fail(e); }
})();
