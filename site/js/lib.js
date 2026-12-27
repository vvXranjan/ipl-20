// Names of past and present teams. meta.json adds any team that joins later.
export const TEAMS = {
  MI: "Mumbai Indians", KKR: "Kolkata Knight Riders", CSK: "Chennai Super Kings", RR: "Rajasthan Royals",
  RCB: "Royal Challengers Bengaluru", SRH: "Sunrisers Hyderabad", PBKS: "Punjab Kings", DC: "Delhi Capitals",
  GT: "Gujarat Titans", LSG: "Lucknow Super Giants", DCH: "Deccan Chargers", PWI: "Pune Warriors",
  GL: "Gujarat Lions", RPS: "Rising Pune Supergiant", KTK: "Kochi Tuskers Kerala",
};
const cache = new Map(), pause = ms => new Promise(r => setTimeout(r, ms));
async function get(name, tag) {
  const stop = new AbortController(), timer = setTimeout(() => stop.abort(), 25000);
  try {
    const r = await fetch(`data/${name}${tag ? `?v=${tag}` : ""}`, { signal: stop.signal, cache: tag ? "default" : "no-cache" });
    if (!r.ok) throw new Error(`status ${r.status}`);
    return await (name.endsWith(".bin") ? r.arrayBuffer() : r.json());
  } finally { clearTimeout(timer); }
}
async function retry(name, tag) {
  for (let i = 0; ; i++) {
    try { return await get(name, tag); } catch (e) {
      if (i === 2) throw new Error(`could not load ${name} (${e.message})`);
      await pause(300 * 3 ** i);
    }
  }
}
/** Fetch once and share. A failure is forgotten, so the next request tries again.
    meta.json is always checked first, and its version keeps every other file from the same update. */
export function load(name) {
  if (!cache.has(name)) cache.set(name, (name === "meta.json" ? retry(name) : loadMeta().then(m => retry(name, m.source.slice(0, 12)))).catch(e => { cache.delete(name); throw e; }));
  return cache.get(name);
}
/** What the data covers: { seasons, completed, live, through, teams, active, source }. */
export async function loadMeta() {
  const m = await load("meta.json");
  Object.keys(m.teams).forEach(t => { if (!Object.prototype.hasOwnProperty.call(TEAMS, t)) TEAMS[t] = m.teams[t]; });
  return m;
}
export async function loadMatches() {
  const { cols, rows } = await load("matches.json");
  return rows.map(r => Object.fromEntries(cols.map((c, i) => [c, r[i]])));
}

const SVG = "http://www.w3.org/2000/svg";
function build(node, attrs, kids) {
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v == null || v === false) continue;
    if (k === "style") node.style.cssText = v;
    else if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else node.setAttribute(k, v === true ? "" : v);
  }
  node.append(...kids.flat(3).filter(k => k != null && k !== false));
  return node;
}
export const h = (tag, attrs, ...kids) => build(document.createElement(tag), attrs, kids);
export const s = (tag, attrs, ...kids) => build(document.createElementNS(SVG, tag), attrs, kids);
export const $ = q => document.querySelector(q);

export const fmt = n => Number(n).toLocaleString("en-IN");
export const pct = p => { const v = p * 100; return v > 0 && v < 1 ? "<1%" : v > 99 && v < 100 ? ">99%" : `${Math.round(v)}%`; };
/** A link clicked in the ordinary way, not opened in a new tab. */
export const plain = e => !(e.defaultPrevented || e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey);
export const day = d => { const [y, m, n] = d.split("-").map(Number); return new Date(y, m - 1, n).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" }); };
export const score = ([r, w]) => w === 10 ? `${r}` : `${r}/${w}`;
export const overs = b => `${Math.floor(b / 6)}.${b % 6}`;
export const scale = (d0, d1, r0, r1) => v => r0 + (v - d0) / (d1 - d0) * (r1 - r0);
export const path = pts => pts.map(([x, y], i) => `${i ? "L" : "M"}${x.toFixed(1)},${y.toFixed(1)}`).join("");
export const result = m => m.won ? `${m.won} won ${m.res.replace(/^Tied, won/, "")}`.replace("  ", " ") : m.res;

export const calm = matchMedia("(prefers-reduced-motion:reduce)");
/** Draw a chart from left to right the first time it is seen. Without support it is simply there. */
export function reveal(...nodes) {
  if (calm.matches || !window.IntersectionObserver) return;
  const io = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { io.unobserve(e.target); e.target.classList.add("draws"); } }), { threshold: .25 });
  nodes.forEach(n => io.observe(n));
}

/** Redraw a chart whenever its container changes width. */
export function chart(node, draw) {
  let w = 0;
  const go = () => { const n = Math.floor(node.clientWidth); if (n && n !== w) { w = n; node.replaceChildren(draw(n)); } };
  const ro = new ResizeObserver(() => requestAnimationFrame(go));   // next frame: drawing here would resize what is being measured
  ro.observe(node); go();
  return () => { w = 0; go(); };
}

const tip = h("div", { class: "tip", role: "status" });
document.body.append(tip);
export function showTip(x, y, ...lines) {
  tip.replaceChildren(...lines.map((l, i) => h(i ? "div" : "strong", null, l)));
  tip.classList.add("on");
  const { width, height } = tip.getBoundingClientRect();
  tip.style.left = `${Math.max(8, Math.min(innerWidth - width - 8, x - width / 2))}px`;
  tip.style.top = `${y - height - 14 < 8 ? y + 20 : y - height - 14}px`;
}
export const hideTip = () => tip.classList.remove("on");
addEventListener("scroll", hideTip, { passive: true });

const here = location.pathname.split("/").pop() || "index.html";
$("#nav")?.append(
  h("a", { class: "mark", href: "index.html" }, "Season Twenty"),
  h("nav", { "aria-label": "Main" }, [["index.html", "Story"], ["match.html", "Matches"], ["players.html", "Players"], ["team.html", "Teams"], ["model.html", "Model"]]
    .map(([u, t]) => h("a", { href: u, "aria-current": u === here && "page" }, t))));
$("#foot")?.append(
  h("p", null, "Ball-by-ball data from ", h("a", { href: "https://cricsheet.org" }, "Cricsheet"), ", used under the ", h("a", { href: "https://opendatacommons.org/licenses/by/1-0/" }, "Open Data Commons Attribution License"), ". Covers every IPL match with recorded play", h("span", { id: "through" }), ". The site checks for new matches every day."),
  h("p", null, "An independent fan project. Not affiliated with the IPL, the BCCI or any franchise."));
loadMeta().then(m => { if ($("#through")) $("#through").textContent = ` up to ${day(m.through)}`; }).catch(() => {});
export function fail(e) {
  console.warn(e);
  ok();
  $("main").prepend(h("p", { class: "error", role: "alert" }, `Something did not load: ${e.message}. Check your connection, then `, h("button", { class: "link", onclick: () => location.reload() }, "try again"), "."));
}
/** Clear any error and tell boot.js the page is alive. */
export function ok() {
  document.documentElement.dataset.ready = "1";
  requestAnimationFrame(() => requestAnimationFrame(() => document.documentElement.classList.add("moves")));      // colours fade from now on, not on arrival
  document.querySelectorAll(".error").forEach(n => n.remove());
}
/** Draw one section. If it breaks, the rest of the page still works. */
export function part(fn) { try { fn(); } catch (e) { console.error(e); } }
