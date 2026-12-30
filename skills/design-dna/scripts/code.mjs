#!/usr/bin/env node
// Reads design decisions from source code: CSS, SCSS, Tailwind, CSS-in-JS, React Native, Vue, Svelte, SVG.
//   node code.mjs <folder|file> [--json OUT]
// It only reads UI files. Dependencies, build output and .env files are skipped.
import { readdirSync, readFileSync, statSync, writeFileSync } from "node:fs";
import { basename, extname, join, relative } from "node:path";
import { summarize } from "./css.mjs";

const SKIP = /^(node_modules|vendor|dist|build|out|coverage|public[\\/]build|storage|target|Pods|__pycache__|\..*)$/;
const STYLES = new Set([".css", ".scss", ".sass", ".less", ".pcss"]);
const MARKUP = new Set([".html", ".htm", ".jsx", ".tsx", ".vue", ".svelte", ".astro", ".php", ".blade", ".erb", ".mdx"]);
const SCRIPTS = new Set([".js", ".ts", ".mjs", ".cjs", ".dart", ".swift", ".kt", ".json"]);

function* walk(path) {
  if (statSync(path).isFile()) return yield path;
  for (const entry of readdirSync(path, { withFileTypes: true })) {
    if (entry.isDirectory()) {
      if (!SKIP.test(entry.name)) yield* walk(join(path, entry.name));
    } else if (entry.isFile()) yield join(path, entry.name);
  }
}

const tally = {};
const add = (kind, key, file) => {
  const row = ((tally[kind] ??= new Map()).get(key) ?? { n: 0, file });
  row.n += 1;
  tally[kind].set(key, row);
};

const hex = (value) => {
  let v = value.slice(1).toUpperCase();
  if (v.length <= 4) v = [...v].map((c) => c + c).join("");
  return `#${v}`;
};

const PROPS = {
  "font-family": "font family", "font-size": "font size", "font-weight": "font weight", "line-height": "line height", "letter-spacing": "letter spacing",
  "border-radius": "radius", "box-shadow": "shadow", padding: "spacing", margin: "spacing", gap: "spacing", "row-gap": "spacing", "column-gap": "spacing",
  transition: "transition", "transition-duration": "transition", "max-width": "max width",
};

const CLASS_GROUPS = [
  ["type class", /^(?:text-(?:xs|sm|base|lg|\d?xl|\[[\d.]+(?:px|rem)\])|font-(?!\[)[\w-]+|leading-[\w.[\]-]+|tracking-[\w.[\]-]+)$/],
  ["radius class", /^rounded(?:-[\w.[\]-]+)?$/],
  ["shadow class", /^shadow(?:-[\w.[\]-]+)?$/],
  ["spacing class", /^(?:p|px|py|pt|pr|pb|pl|m|mx|my|mt|mr|mb|ml|gap|gap-x|gap-y|space-x|space-y)-[\w.[\]-]+$/],
  ["colour class", /^(?:bg|text|border|ring|fill|stroke|from|via|to)-(?!opacity|xs|sm|base|lg|\d?xl|left|right|center|wrap|nowrap|balance|clip|t$|b$|l$|r$|x$|y$)[a-z][\w/.[\]#%-]*$/],
];

function scan(file, root) {
  const ext = extname(file).toLowerCase();
  const name = relative(root, file) || basename(file);
  if (!STYLES.has(ext) && !MARKUP.has(ext) && !SCRIPTS.has(ext) && ext !== ".svg") return null;
  if (/(^|[\\/])(package(-lock)?|composer|tsconfig[\w.-]*)\.json$|\.min\.|\.lock$|\.(test|spec)\./.test(name) || statSync(file).size > 600_000) return null;
  const text = readFileSync(file, "utf8");
  const code = text.replace(/\/\*[\s\S]*?\*\//g, " ");
  if (ext === ".json" && !/token|theme|color|palette|design/i.test(name)) return null;
  const styles = STYLES.has(ext) ? text : [...text.matchAll(/<style[^>]*>([\s\S]*?)<\/style>/g)].map((m) => m[1]).join("\n");
  const found = styles ? summarize(styles) : null;

  // A colour needs a letter-free boundary so ids such as #fade-in are not counted.
  for (const [value] of code.matchAll(/#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3,4})(?![\w-])/g)) {
    if (/^#\d{3,4}$/.test(value) && !STYLES.has(ext)) continue; // issue numbers such as #123
    add("colour", hex(value), name);
  }
  for (const [value] of code.matchAll(/\b(?:rgba?|hsla?|oklch|oklab|lab|lch)\(\s*[\d.][^()]*\)/g)) add("colour", value.replace(/\s+/g, " "), name);
  for (const [, value] of code.matchAll(/\bColor\((0x[0-9a-fA-F]{8})\)/g)) add("colour", `#${value.slice(4).toUpperCase()} (alpha ${value.slice(2, 4)})`, name);

  if (styles) {
    for (const [, prop, value] of styles.matchAll(/(?:^|[;{\s])(font-family|font-size|font-weight|line-height|letter-spacing|border-radius|box-shadow|padding|margin|row-gap|column-gap|gap|transition-duration|transition|max-width)(?:-(?:top|right|bottom|left|block|inline))?\s*:\s*([^;{}]+)/g)) {
      add(PROPS[prop], value.trim().replace(/\s+/g, " ").slice(0, 120), name);
    }
  }
  const scripts = STYLES.has(ext) ? "" : code.replace(/<style[^>]*>[\s\S]*?<\/style>/g, " ");
  for (const [, prop, value] of scripts.matchAll(/\b(fontSize|fontWeight|fontFamily|lineHeight|letterSpacing|borderRadius|boxShadow|padding(?:Horizontal|Vertical|Top|Bottom|Left|Right)?|margin(?:Horizontal|Vertical|Top|Bottom)?|gap)\s*:\s*(['"`][^'"`\n]{1,120}['"`]|-?[\d.]+)/g)) {
    const key = prop.replace(/(Horizontal|Vertical|Top|Bottom|Left|Right)$/, "").replace(/[A-Z]/g, (c) => `-${c.toLowerCase()}`);
    add(PROPS[key], value.replace(/^['"`]|['"`]$/g, ""), name);
  }
  if (MARKUP.has(ext) || /\.(js|ts)$/.test(ext)) {
    for (const [, words] of code.matchAll(/["'`]([^"'`\n]{2,600})["'`]/g)) {
      if (!/[a-z]-[a-z0-9[]|rounded|shadow/.test(words) || /[<>;]/.test(words)) continue;
      for (const word of words.split(/\s+/)) {
        const parts = word.split(/:(?![^[]*\])/);
        const plain = parts.pop();
        const group = CLASS_GROUPS.find(([, test]) => test.test(plain));
        if (group) add(group[0], [...parts, plain].join(":"), name);
      }
    }
  }
  return found && { file: name, ...found };
}

const [target, flag, out] = process.argv.slice(2);
try {
  if (!target) throw new Error("Usage: code.mjs <folder|file> [--json OUT]");
  const root = statSync(target).isDirectory() ? target : join(target, "..");
  const sheets = [];
  const guides = [];
  let files = 0;
  for (const file of walk(target)) {
    if (/(tailwind\.config|theme|tokens?|palette|colors?|typography)\.[\w.]+$/i.test(basename(file)) || /^(DESIGN|STYLEGUIDE)[\w-]*\.md$/i.test(basename(file))) guides.push(relative(root, file) || basename(file));
    const found = scan(file, root);
    if (found) sheets.push(found);
    if (found !== null || tally.colour) files += 1;
  }
  console.log(`# Code: ${target}`);
  if (guides.length) console.log(`\n## Read these files yourself, they define the theme\n${guides.slice(0, 20).join("\n")}`);
  const variables = sheets.flatMap((s) => s.variables.map((v) => ({ ...v, file: s.file })));
  if (variables.length) {
    console.log(`\n## Declared variables (${variables.length}; first 200)`);
    for (const v of variables.slice(0, 200)) console.log(`${v.name}: ${v.value.slice(0, 110)}${/^(:root|file)$/.test(v.where) ? "" : `  [${v.where.slice(0, 60)}]`}  (${v.file})`);
  }
  const faces = sheets.flatMap((s) => s.faces.map((f) => `${f["font-family"]} ${f["font-weight"] ?? 400}`));
  if (faces.length) console.log(`\n## Font files\n${[...new Set(faces)].join("; ")}`);
  const points = {};
  for (const s of sheets) for (const [k, n] of Object.entries(s.breakpoints)) points[k] = (points[k] ?? 0) + n;
  if (Object.keys(points).length) console.log(`\n## Breakpoints\n${Object.entries(points).sort((a, b) => b[1] - a[1]).map(([k, n]) => `${k} x${n}`).join("; ")}`);
  for (const [kind, table] of Object.entries(tally)) {
    const rows = [...table].sort((a, b) => b[1].n - a[1].n);
    console.log(`\n## ${kind} (${rows.length} different)`);
    const long = /shadow$|colour$|transition/.test(kind);
    if (long) for (const [k, v] of rows.slice(0, 36)) console.log(`${k}  x${v.n}  ${v.file}`);
    else console.log(rows.slice(0, 50).map(([k, v]) => `${k} x${v.n}`).join("; "));
  }
  if (!variables.length && !Object.keys(tally).length) console.log("No design values found here.");
  if (flag === "--json" && out) {
    writeFileSync(out, JSON.stringify({ sheets, guides, tally: Object.fromEntries(Object.entries(tally).map(([k, t]) => [k, Object.fromEntries(t)])) }, null, 1));
    console.log(`\nFull data: ${out}`);
  }
} catch (error) {
  console.error(`ERROR ${error.message}`);
  process.exitCode = 1;
}
