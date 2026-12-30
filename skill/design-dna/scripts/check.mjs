#!/usr/bin/env node
// Checks a generated design system for mistakes, and can draw a preview of its tokens.
//   node check.mjs DIR                                   report errors; exit code 1 if there are any
//   node check.mjs DIR --preview OUT.html [--reference IMAGE]
import { existsSync, readdirSync, readFileSync, writeFileSync } from "node:fs";
import { basename, join, resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { readCss } from "./css.mjs";

const REQUIRED = ["README.md", "tokens.md", "colors.md", "typography.md", "layout.md", "surfaces.md", "components.md"];
const CONFIDENCE = ["exact", "measured", "estimated", "proposed"];

const errors = [];
const notes = [];
const args = process.argv.slice(2);
const dir = args[0];
const option = (name) => (args.includes(name) ? args[args.indexOf(name) + 1] : undefined);
if (!dir || !existsSync(dir)) {
  console.error("Usage: check.mjs DIR [--preview OUT.html] [--reference IMAGE]");
  process.exit(2);
}

const files = Object.fromEntries(readdirSync(dir).filter((f) => f.endsWith(".md")).map((f) => [f, readFileSync(join(dir, f), "utf8").replace(/\r\n?/g, "\n")]));
for (const name of REQUIRED) if (!files[name]) errors.push(`${name} is missing`);

// ---------- tokens ----------

const modes = {}; // mode -> { token: value }
for (const [, css] of (files["tokens.md"] ?? "").matchAll(/```css\n([\s\S]*?)```/g)) {
  readCss(css, ({ context, selector, prop, value }) => {
    if (!prop.startsWith("--")) return;
    const where = [...context.filter((c) => !c.startsWith("@theme")), /^(:root|)$/.test(selector) ? "" : selector].filter(Boolean).join(" ") || "base";
    const mode = (modes[where] ??= {});
    if (prop in mode && mode[prop] !== value) errors.push(`tokens.md: ${prop} is declared twice in ${where} with different values`);
    mode[prop] = value.replace(/\s+/g, " ");
  });
}
const base = modes.base ?? {};
if (!Object.keys(base).length) errors.push("tokens.md has no ```css block with a :root of custom properties");
for (const [mode, tokens] of Object.entries(modes)) {
  for (const name of Object.keys(tokens)) if (mode !== "base" && !(name in base)) errors.push(`tokens.md: ${name} exists only in ${mode}, not in :root`);
}

function value(name, mode = "base", trail = []) {
  if (trail.includes(name)) return void errors.push(`tokens.md: ${[...trail, name].join(" -> ")} refers to itself`);
  const raw = modes[mode]?.[name] ?? base[name];
  return raw?.replace(/var\((--[\w-]+)(?:,[^)]*)?\)/g, (all, inner) => value(inner, mode, [...trail, name]) ?? all);
}

// ---------- tables ----------

const plain = (cell) => cell.replace(/[`*]/g, "").trim();
const same = (v) => plain(v).toLowerCase().replace(/\s+/g, " ").replace(/\s*,\s*/g, ", ").replace(/(^|[\s(,])\.(\d)/g, "$10.$2").replace(/["']/g, "");
function* tables(text) {
  const lines = text.replace(/```[\s\S]*?```/g, "").split("\n");
  for (let i = 0; i + 1 < lines.length; i++) {
    if (!/^\s*\|/.test(lines[i]) || !/^\s*\|[\s:|-]+\|\s*$/.test(lines[i + 1])) continue;
    const cells = (line) => line.trim().replace(/^\||\|$/g, "").split(/(?<!\\)\|/).map((c) => c.trim());
    const head = cells(lines[i]).map((c) => plain(c).toLowerCase());
    const rows = [];
    for (i += 2; i < lines.length && /^\s*\|/.test(lines[i]); i++) rows.push(Object.fromEntries(cells(lines[i]).map((c, n) => [head[n], c])));
    yield { head, rows };
  }
}

const documented = {};
const counts = Object.fromEntries(CONFIDENCE.map((c) => [c, 0]));
for (const [file, text] of Object.entries(files)) {
  for (const { head, rows } of tables(text)) {
    if (head[0] === "token" && head.includes("value")) {
      for (const need of ["source", "confidence"]) if (file === "tokens.md" && !head.includes(need)) errors.push(`${file}: the token table "${head.join(" | ")}" has no ${need} column`);
      for (const row of rows) {
        const name = plain(row.token).split(/\s/)[0];
        if (!(name in base)) {
          errors.push(`${file}: ${name} is in a table but not in the css block of tokens.md`);
          continue;
        }
        const allowed = [base[name], value(name)].map(same);
        if (!allowed.includes(same(row.value))) errors.push(`${file}: ${name} says ${plain(row.value)}, but tokens.md declares ${base[name]}`);
        if (file !== "tokens.md") continue;
        documented[name] = row;
        const confidence = plain(row.confidence ?? "").toLowerCase();
        if (!CONFIDENCE.includes(confidence)) errors.push(`${file}: ${name} has confidence "${confidence}"; use ${CONFIDENCE.join(", ")}`);
        else counts[confidence] += 1;
        if (!plain(row.source ?? "")) errors.push(`${file}: ${name} has no source`);
      }
    }
    if (head.includes("text") && head.includes("background") && head.includes("ratio")) {
      for (const row of rows) checkContrast(file, row);
    }
  }
}
for (const name of Object.keys(base)) if (!documented[name]) errors.push(`tokens.md: ${name} is in the css block but has no table row, so its source is unknown`);

// ---------- contrast ----------

function rgb(text, mode) {
  const token = text.match(/--[\w-]+/)?.[0];
  const color = (token ? value(token, mode) : plain(text)) ?? "";
  const hex = color.match(/^#([0-9a-f]{3}|[0-9a-f]{6})$/i)?.[1];
  if (hex) return (hex.length === 3 ? [...hex].map((c) => c + c) : hex.match(/../g)).map((c) => parseInt(c, 16));
  const parts = color.match(/^rgb\(\s*(\d+)[\s,]+(\d+)[\s,]+(\d+)\s*\)$/);
  return parts?.slice(1).map(Number);
}
function contrast(a, b) {
  const [x, y] = [a, b].map((c) => {
    const [r, g, l] = c.map((v) => (v / 255 <= 0.04045 ? v / 255 / 12.92 : ((v / 255 + 0.055) / 1.055) ** 2.4));
    return 0.2126 * r + 0.7152 * g + 0.0722 * l;
  });
  return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05);
}
function checkContrast(file, row) {
  const wanted = plain(row.mode ?? "").toLowerCase();
  const mode = wanted && !/^(light|base|default)$/.test(wanted) ? Object.keys(modes).find((m) => m.toLowerCase().includes(wanted)) : "base";
  const pair = `${plain(row.text)} on ${plain(row.background)}`;
  if (!mode) return void errors.push(`${file}: no mode called ${wanted} in tokens.md (contrast of ${pair})`);
  const [a, b] = [rgb(row.text, mode), rgb(row.background, mode)];
  if (!a || !b) return void errors.push(`${file}: cannot compute the contrast of ${pair}; use solid colour tokens`);
  const real = contrast(a, b);
  const said = parseFloat(plain(row.ratio));
  if (!(Math.abs(real - said) <= 0.06)) errors.push(`${file}: contrast of ${pair} is ${real.toFixed(2)}, not ${plain(row.ratio)}`);
  const result = plain(row.result ?? "").toLowerCase();
  const right = real >= 7 ? "AAA" : real >= 4.5 ? "AA" : real >= 3 ? "large text only" : "fail";
  if (result && !result.startsWith(right.toLowerCase())) errors.push(`${file}: ${pair} at ${real.toFixed(2)} should be marked "${right}", not "${plain(row.result)}"`);
}

// ---------- text ----------

const known = new Set(Object.keys(modes).flatMap((m) => Object.keys(modes[m]).flatMap((n) => (value(n, m) ?? "").toUpperCase().match(/#[0-9A-F]{3,8}\b/g) ?? [])));
for (const [file, text] of Object.entries(files)) {
  for (const [name] of text.matchAll(/(?<![\w-])--[a-z][\w-]*[a-z0-9](?![\w-]*\*)/gi)) if (!(name in base)) errors.push(`${file}: ${name} is used but never defined`);
  if (file !== "tokens.md") {
    for (const [color] of text.matchAll(/(?<![\w&/])#(?:[0-9a-f]{8}|[0-9a-f]{6}|[0-9a-f]{3})\b(?!-)/gi)) {
      if (/^#\d{3}$/.test(color)) continue;
      if (!known.has(color.toUpperCase())) errors.push(`${file}: ${color} is not the value of any token`);
    }
  }
  for (const [found] of text.matchAll(/\b(?:TODO|TBD|FIXME|lorem ipsum)\b|<(?:value|name|token|description|source|file|hex)>/gi)) errors.push(`${file}: unfinished text "${found}"`);
  for (const [, link] of text.matchAll(/\]\((?!https?:|#|mailto:)([^)#\s]+)/g)) if (!existsSync(join(dir, link))) errors.push(`${file}: link to ${link}, which does not exist`);
}
const byValue = {};
for (const [name, raw] of Object.entries(base)) if (/^#/.test(raw)) (byValue[raw.toUpperCase()] ??= []).push(name);
for (const [color, names] of Object.entries(byValue)) if (names.length > 1) notes.push(`${names.join(", ")} all repeat ${color}; let one refer to the other with var()`);

const unique = [...new Set(errors)];
console.log(`${Object.keys(base).length} tokens: ${CONFIDENCE.map((c) => `${counts[c]} ${c}`).join(", ")}; modes: ${Object.keys(modes).join(", ") || "none"}`);
for (const e of unique) console.log("ERROR", e);
for (const n of notes) console.log("NOTE", n);
console.log(unique.length ? `${unique.length} errors` : "OK: no errors");
process.exitCode = unique.length ? 1 : 0;

// ---------- preview ----------

const out = option("--preview");
if (out) {
  const escape = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
  const names = Object.keys(base);
  const isColor = (n) => /^(#|rgb|hsl|oklch|oklab|lab|lch|color\()/i.test(value(n) ?? "");
  const pick = (test) => names.filter((n) => test(n, value(n) ?? ""));
  const badge = (n) => `<i class="${escape(plain(documented[n]?.confidence ?? "").toLowerCase())}">${escape(plain(documented[n]?.confidence ?? "?"))}</i>`;
  const caption = (n) => `<b>${escape(n)}</b><span>${escape(value(n))}</span>${badge(n)}`;
  const block = (title, list, draw) => (list.length ? `<h2>${title}</h2><div class="grid">${list.map((n) => `<figure>${draw(n)}<figcaption>${caption(n)}</figcaption></figure>`).join("")}</div>` : "");
  const families = pick((n) => /font-(family|sans|serif|mono|body|heading|display)/.test(n) || /^--font-[a-z]+$/.test(n)).filter((n) => /[a-z]{3}/i.test(value(n)) && !/^\d/.test(value(n)));
  const sizes = pick((n, v) => /(text|font-size|size)-/.test(n) && /^[\d.]+(px|rem|em)$/.test(v) && !/(icon|control|container)/.test(n)).sort((a, b) => parseFloat(value(b)) - parseFloat(value(a)));
  const reference = option("--reference");
  const css = Object.entries(modes).map(([mode, tokens]) => {
    const body = Object.entries(tokens).map(([k, v]) => `${k}:${v};`).join("");
    return mode === "base" ? `:root{${body}}` : "";
  }).join("");
  const dark = Object.keys(modes).filter((m) => m !== "base");
  writeFileSync(out, `<!doctype html><html lang="en"><meta charset="utf-8"><title>Design system preview</title><style>${css}
body{margin:0;padding:40px;background:#fff;color:#1a1a1a;font:14px/1.5 system-ui,sans-serif}h1{font-size:24px;margin:0 0 4px}h2{font-size:15px;margin:36px 0 12px;border-bottom:1px solid #ddd;padding-bottom:6px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(190px,1fr));gap:20px}figure{margin:0}figcaption{font-size:12px;display:grid;margin-top:8px;overflow-wrap:anywhere}figcaption span{color:#555}
i{font-style:normal;font-size:11px;color:#555}i.estimated,i.proposed{color:#a33d00;font-weight:600}.s{height:72px;border:1px solid #0001;border-radius:4px}.b{height:72px;background:#fff;border:1px solid #bbb}.m{height:12px;background:#4a6cf7}
.t{white-space:nowrap;overflow:hidden;border-bottom:1px solid #eee;padding:8px 0}.t small{font:12px system-ui;color:#555}img{max-width:100%;border:1px solid #ccc}.cols{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:4px 20px}</style>
<h1>Design system preview</h1><p>${names.length} tokens: ${CONFIDENCE.map((c) => `${counts[c]} ${c}`).join(", ")}</p>
${reference ? `<h2>Reference</h2><img alt="Reference" src="${pathToFileURL(resolve(reference)).href}">` : ""}
${block("Colours", pick(isColor), (n) => `<div class="s" style="background:var(${n})"></div>`)}
${dark.map((mode) => `<h2>Colours: ${escape(mode)}</h2><div class="grid">${Object.keys(modes[mode]).map((n) => `<figure><div class="s" style="background:${escape(value(n, mode))}"></div><figcaption><b>${escape(n)}</b><span>${escape(value(n, mode))}</span></figcaption></figure>`).join("")}</div>`).join("")}
${block("Gradients", pick((n, v) => /gradient\(/.test(v)), (n) => `<div class="s" style="background:var(${n})"></div>`)}
${sizes.length ? `<h2>Type sizes${families.length ? ` in ${escape(value(families[0]))}` : ""}</h2>${sizes.map((n) => `<div class="t" style="font-family:${families.length ? `var(${families[0]})` : "inherit"};font-size:var(${n});line-height:1.3">The quick brown fox 0123 <small>${escape(n)} ${escape(value(n))} ${badge(n)}</small></div>`).join("")}` : ""}
${families.length > 1 ? `<h2>Font families</h2>${families.map((n) => `<div class="t" style="font:24px/1.4 var(${n})">The quick brown fox 0123 <small>${escape(n)} ${escape(value(n))}</small></div>`).join("")}` : ""}
${block("Radius", pick((n) => /radius|rounded/.test(n)), (n) => `<div class="b" style="border-radius:var(${n})"></div>`)}
${block("Shadows", pick((n) => /shadow|elevation/.test(n)), (n) => `<div class="b" style="border:0;box-shadow:var(${n})"></div>`)}
${block("Spacing", pick((n, v) => /space|spacing|gap/.test(n) && /^[\d.]+(px|rem|em)$/.test(v)), (n) => `<div class="m" style="width:var(${n})"></div>`)}
</html>`);
  console.log(`preview: ${basename(out)}`);
}
