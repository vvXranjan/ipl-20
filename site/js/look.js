// Team colours for the whole site: field, ink on it, and a mark that stays readable on the pale sections.
const OWN = {
  CSK: ["#f7c600", "#1b1703", "#8f6600"], MI: ["#04386b", "#ffffff", "#0b5aa8"], KKR: ["#351c5c", "#ffffff", "#5a359a"],
  RCB: ["#b5121b", "#ffffff", "#c4161f"], RR: ["#a8175f", "#ffffff", "#c61f72"], SRH: ["#ea6a24", "#200a02", "#bf420c"],
  GT: ["#16263f", "#ffffff", "#2b4a77"], DC: ["#17479e", "#ffffff", "#1d52b5"], PBKS: ["#7d0f2b", "#ffffff", "#a3183d"], LSG: ["#086478", "#ffffff", "#0a7087"],
  DCH: ["#3c4a5c", "#ffffff", "#4d6078"], RPS: ["#5b2a86", "#ffffff", "#6d389c"], GL: ["#a83c06", "#ffffff", "#b84208"], PWI: ["#256b7d", "#ffffff", "#256b7d"], KTK: ["#6a3d00", "#ffffff", "#804a00"],
};
// A team that joins later gets the next of these until it is given its own.
const SPARE = [["#1d5c3a", "#ffffff", "#24744a"], ["#4b4453", "#ffffff", "#6a6076"], ["#7a4a12", "#ffffff", "#8f5716"], ["#1f4e6b", "#ffffff", "#286488"]];

/** Colours of every team in the data, known ones first. */
export function look(meta) {
  const codes = Object.keys(meta.teams), known = Object.keys(OWN).filter(k => codes.includes(k)), out = Object.create(null);
  known.forEach(k => { out[k] = OWN[k]; });
  codes.filter(k => !known.includes(k)).forEach((k, i) => { out[k] = SPARE[i % SPARE.length]; });
  return out;
}
const rgb = c => [1, 3, 5].map(i => parseInt(c.slice(i, i + 2), 16));
/** t parts of a to 1 - t of b */
export const mix = (a, b, t) => { const p = rgb(a), q = rgb(b); return `#${p.map((v, i) => Math.round(v * t + q[i] * (1 - t)).toString(16).padStart(2, "0")).join("")}`; };
const near = (a, b) => { const p = rgb(a), q = rgb(b); return Math.hypot(...p.map((v, i) => v - q[i])) < 95; };
/** Two sides that meet: [field, ink] for each. When they look alike, the second wears a pale version of its own colour. */
export const pair = (a, b) => [[a[0], a[1]], near(a[0], b[0]) ? [mix(b[0], "#ffffff", .42), "#260a11"] : [b[0], b[1]]];
/** Two marks for one chart on a pale ground. */
export const marks = (a, b) => [a[2], near(a[2], b[2]) ? "#260a11" : b[2]];
