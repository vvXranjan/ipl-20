// Team colours for the whole site: field, ink on it, and a mark that stays readable on the pale sections.
// AWAY is the second colour a team changes into when it meets one that looks like it.
const OWN = {
  CSK: ["#f7c600", "#1b1703", "#8f6600"], MI: ["#04386b", "#ffffff", "#0b5aa8"], KKR: ["#351c5c", "#ffffff", "#5a359a"],
  RCB: ["#b5121b", "#ffffff", "#c4161f"], RR: ["#a8175f", "#ffffff", "#c61f72"], SRH: ["#ea6a24", "#200a02", "#bf420c"],
  GT: ["#16263f", "#ffffff", "#2b4a77"], DC: ["#17479e", "#ffffff", "#1d52b5"], PBKS: ["#7d0f2b", "#ffffff", "#a3183d"], LSG: ["#086478", "#ffffff", "#0a7087"],
  DCH: ["#3c4a5c", "#ffffff", "#4d6078"], RPS: ["#5b2a86", "#ffffff", "#6d389c"], GL: ["#a83c06", "#ffffff", "#b84208"], PWI: ["#256b7d", "#ffffff", "#256b7d"], KTK: ["#6a3d00", "#ffffff", "#804a00"],
};
const AWAY = {
  CSK: "#1f62b8", MI: "#e0b040", KKR: "#e6b53c", RCB: "#dcb257", RR: "#f5a3cd", SRH: "#1f1a1a", GT: "#cfae6a", DC: "#e8505a", PBKS: "#d9b48c", LSG: "#f28a4a",
  DCH: "#b9c6d6", RPS: "#ee86bd", GL: "#24509a", PWI: "#9fd3df", KTK: "#f29a3c",
};
// A team that joins later gets the next of these until it is given its own.
const SPARE = [["#1d5c3a", "#ffffff", "#24744a"], ["#4b4453", "#ffffff", "#6a6076"], ["#7a4a12", "#ffffff", "#8f5716"], ["#1f4e6b", "#ffffff", "#286488"]];

/** Colours of every team in the data, known ones first. */
export function look(meta) {
  const codes = Object.keys(meta.teams), known = Object.keys(OWN).filter(k => codes.includes(k)), out = Object.create(null);
  known.forEach(k => { out[k] = [...OWN[k], AWAY[k]]; });
  codes.filter(k => !known.includes(k)).forEach((k, i) => { out[k] = SPARE[i % SPARE.length]; });
  return out;
}
const rgb = c => [1, 3, 5].map(i => parseInt(c.slice(i, i + 2), 16));
/** t parts of a to 1 - t of b */
export const mix = (a, b, t) => { const p = rgb(a), q = rgb(b); return `#${p.map((v, i) => Math.round(v * t + q[i] * (1 - t)).toString(16).padStart(2, "0")).join("")}`; };
const light = c => rgb(c).reduce((sum, v, i) => { v /= 255; return sum + [.2126, .7152, .0722][i] * (v <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4); }, 0);
const contrast = (a, b) => { const [hi, lo] = [light(a), light(b)].sort((p, q) => q - p); return (hi + .05) / (lo + .05); };
const INK = "#260a11", readable = c => { while (contrast(c, "#fbf8f8") < 4.6) c = mix(c, "#000000", .94); return c; };
const near = (a, b) => { const p = rgb(a), q = rgb(b); return Math.hypot(...p.map((v, i) => v - q[i])) < 95; };
const away = t => t[3] || mix(t[0], "#ffffff", .42);
/** Two sides that meet: [field, ink] for each. When they look alike, the second changes into its other colour. */
export const pair = (a, b) => {
  if (!near(a[0], b[0])) return [[a[0], a[1]], [b[0], b[1]]];
  const c = away(b); return [[a[0], a[1]], [c, contrast(c, "#ffffff") > 4.5 ? "#ffffff" : INK]];
};
/** Two marks for one chart on a pale ground, matching pair(). */
export const marks = (a, b) => { const c = near(a[0], b[0]) ? readable(away(b)) : b[2]; return [a[2], near(a[2], c) ? INK : c]; };
