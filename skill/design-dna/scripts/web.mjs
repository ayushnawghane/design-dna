#!/usr/bin/env node
// Reads a design from a live page or a local HTML/SVG file through Chrome or Edge.
//
//   node web.mjs extract <url|file> --out DIR [--viewports 1440x900,390x844] [--no-dark] [--wait 1500]
//   node web.mjs shot    <url|file> OUT.png [--width 1440] [--height 900] [--scale 1] [--selector ".card"] [--full]
//   node web.mjs fonts   "text" --fonts "Inter,Roboto" --weights 400,700 --out DIR
//
// Works with Node 22+ or Bun and has no packages to install. The browser starts with an empty
// temporary profile, so it never uses your logins. Set DESIGN_DNA_BROWSER to pick a browser.
import { spawn } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { homedir, tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { summarize } from "./css.mjs";

const pause = (ms) => new Promise((done) => setTimeout(done, ms));

/** Waits for a promise, but no longer than ms. The timer is cleared so the script can exit at once. */
const within = async (promise, ms) => {
  let timer;
  await Promise.race([promise, new Promise((done) => (timer = setTimeout(done, ms)))]);
  clearTimeout(timer);
};

function findBrowser() {
  const env = process.env;
  const roots = [env.PROGRAMFILES, env["PROGRAMFILES(X86)"], env.LOCALAPPDATA].filter(Boolean);
  const list = [
    env.DESIGN_DNA_BROWSER,
    ...roots.map((r) => join(r, "Google/Chrome/Application/chrome.exe")),
    ...roots.map((r) => join(r, "Microsoft/Edge/Application/msedge.exe")),
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    join(homedir(), "Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
    "/usr/bin/google-chrome", "/usr/bin/google-chrome-stable", "/usr/bin/chromium", "/usr/bin/chromium-browser",
    "/snap/bin/chromium", "/usr/bin/microsoft-edge",
  ];
  const found = list.find((p) => p && existsSync(p));
  if (!found) throw new Error("Chrome or Edge was not found. Set DESIGN_DNA_BROWSER to its full path.");
  return found;
}

async function openBrowser() {
  const profile = mkdtempSync(join(tmpdir(), "design-dna-"));
  const child = spawn(findBrowser(), [
    "--headless=new", "--remote-debugging-port=0", `--user-data-dir=${profile}`, "--no-first-run", "--no-default-browser-check",
    "--disable-extensions", "--disable-sync", "--hide-scrollbars", "--mute-audio", "--force-color-profile=srgb",
    "--font-render-hinting=none", "--disable-lcd-text", "about:blank",
  ], { stdio: "ignore" });
  const portFile = join(profile, "DevToolsActivePort");
  let address;
  for (let i = 0; i < 150 && !address; i++) {
    await pause(100);
    if (existsSync(portFile)) {
      const [port, path] = readFileSync(portFile, "utf8").trim().split("\n");
      if (path) address = `ws://127.0.0.1:${port}${path}`;
    }
  }
  if (!address) {
    child.kill();
    throw new Error("The browser did not start.");
  }
  const socket = new WebSocket(address);
  await new Promise((done, fail) => {
    socket.onopen = done;
    socket.onerror = () => fail(new Error("Could not connect to the browser."));
  });
  let nextId = 0;
  const waiting = new Map();
  const listeners = new Set();
  socket.onmessage = ({ data }) => {
    const message = JSON.parse(data);
    if (message.id) {
      const { done, fail, method } = waiting.get(message.id);
      waiting.delete(message.id);
      message.error ? fail(new Error(`${method}: ${message.error.message}`)) : done(message.result);
    } else {
      for (const listener of listeners) listener(message);
    }
  };
  const send = (method, params = {}, sessionId) =>
    new Promise((done, fail) => {
      const id = ++nextId;
      const timer = setTimeout(() => {
        waiting.delete(id);
        fail(new Error(`${method} took longer than 60 seconds.`));
      }, 60000);
      const clear = (next) => (value) => {
        clearTimeout(timer);
        next(value);
      };
      waiting.set(id, { done: clear(done), fail: clear(fail), method });
      socket.send(JSON.stringify({ id, method, params, sessionId }));
    });
  return {
    async page() {
      const { targetId } = await send("Target.createTarget", { url: "about:blank" });
      const { sessionId } = await send("Target.attachToTarget", { targetId, flatten: true });
      const page = {
        send: (method, params) => send(method, params, sessionId),
        on(method, action) {
          const listener = (m) => m.sessionId === sessionId && m.method === method && action(m.params);
          listeners.add(listener);
          return () => listeners.delete(listener);
        },
        async run(fn, ...args) {
          const { result, exceptionDetails } = await page.send("Runtime.evaluate", {
            expression: `(${fn})(...${JSON.stringify(args)})`, awaitPromise: true, returnByValue: true,
          });
          if (exceptionDetails) throw new Error(exceptionDetails.exception?.description ?? exceptionDetails.text);
          return result.value;
        },
      };
      await page.send("Page.enable");
      await page.send("Runtime.enable");
      return page;
    },
    async close() {
      const exited = new Promise((done) => child.once("exit", done));
      await send("Browser.close").catch(() => child.kill());
      await within(exited, 5000);
      // Only this run's own temporary profile. Windows can hold the files for a moment.
      try {
        rmSync(profile, { recursive: true, force: true, maxRetries: 10, retryDelay: 200 });
      } catch {
        console.error(`NOTE Temporary browser profile left at ${profile}`);
      }
    },
  };
}

function address(target) {
  if (/^https?:\/\//i.test(target)) return target;
  const path = resolve(target);
  if (existsSync(path)) return pathToFileURL(path).href;
  if (/^[\w-]+(\.[\w-]+)+(\/|$)/.test(target)) return `https://${target}`;
  throw new Error(`No such file or address: ${target}`);
}

async function visit(page, target, { width, height, scale = 1, mobile = false, dark = false, wait = 1500 }) {
  await page.send("Emulation.setDeviceMetricsOverride", { width, height, deviceScaleFactor: scale, mobile });
  await page.send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-color-scheme", value: dark ? "dark" : "light" }] });
  let status = 0;
  await page.send("Network.enable");
  const stop = page.on("Network.responseReceived", (e) => {
    if (e.type === "Document" && !status) status = e.response.status;
  });
  const loaded = new Promise((done) => {
    const off = page.on("Page.loadEventFired", () => (off(), done(true)));
  });
  const { errorText } = await page.send("Page.navigate", { url: address(target) });
  if (errorText) throw new Error(`Could not open ${target}: ${errorText}`);
  await within(loaded, 30000);
  await page.run(async (ms) => {
    // Scroll through once so lazy content and scroll-in effects appear, then settle at the top.
    const step = innerHeight * 0.8;
    for (let y = 0, n = 0; y < document.documentElement.scrollHeight && n < 40; y += step, n++) {
      scrollTo(0, y);
      await new Promise((r) => setTimeout(r, 60));
    }
    scrollTo(0, 0);
    await Promise.race([document.fonts.ready, new Promise((r) => setTimeout(r, 5000))]);
    await new Promise((r) => setTimeout(r, ms));
  }, wait);
  stop();
  return status;
}

async function screenshot(page, file, { full = false, selector, width, height } = {}) {
  let clip;
  if (selector) {
    clip = await page.run((s) => {
      const r = document.querySelector(s)?.getBoundingClientRect();
      return r && { x: r.x + scrollX, y: r.y + scrollY, width: r.width, height: r.height };
    }, selector);
    if (!clip) throw new Error(`Nothing on the page matches ${selector}`);
  } else if (full) {
    const tall = await page.run(() => Math.max(document.documentElement.scrollHeight, document.body?.scrollHeight ?? 0));
    clip = { x: 0, y: 0, width, height: Math.min(Math.max(tall, height), 14000) };
  }
  const { data } = await page.send("Page.captureScreenshot", {
    format: "png", captureBeyondViewport: Boolean(clip), ...(clip && { clip: { ...clip, scale: 1 } }),
  });
  writeFileSync(file, Buffer.from(data, "base64"));
}

/** Runs inside the page. Reads computed styles of every visible element. */
function collect() {
  const canvas = Object.assign(document.createElement("canvas"), { width: 1, height: 1 });
  const paint = canvas.getContext("2d", { willReadFrequently: true });
  const cache = new Map();
  const color = (value) => {
    if (cache.has(value)) return cache.get(value);
    let r, g, b, a;
    const plain = value.match(/^rgba?\(([\d.]+), ([\d.]+), ([\d.]+)(?:, ([\d.]+))?\)$/);
    if (plain) {
      [r, g, b] = plain.slice(1, 4).map((v) => Math.round(Number(v)));
      a = plain[4] === undefined ? 1 : Number(plain[4]);
    } else {
      // Other colour spaces: let the browser convert at full opacity and read alpha from the text.
      const slash = value.match(/\/\s*([\d.]+)(%?)\s*\)$/);
      a = slash ? Number(slash[1]) / (slash[2] ? 100 : 1) : 1;
      paint.clearRect(0, 0, 1, 1);
      paint.fillStyle = "#000";
      paint.fillStyle = value.replace(/\/\s*[\d.]+%?\s*\)$/, ")");
      paint.fillRect(0, 0, 1, 1);
      [r, g, b] = paint.getImageData(0, 0, 1, 1).data;
    }
    const hex = "#" + [r, g, b].map((v) => v.toString(16).padStart(2, "0")).join("").toUpperCase();
    const result = a === 0 ? null : a < 1 ? `${hex} ${Math.round(a * 100)}%` : hex;
    cache.set(value, result);
    return result;
  };
  const tally = {};
  const add = (kind, key, amount = 1, sample) => {
    if (!key) return;
    const row = ((tally[kind] ??= {})[key] ??= { n: 0, weight: 0, sample });
    row.n += 1;
    row.weight += amount;
  };
  const colorsIn = (text) => text.replace(/(?:rgba?|oklch|oklab|lab|lch|color|hsla?)\([^()]*\)/g, (c) => color(c) ?? "transparent");
  const px = (v) => Math.round(parseFloat(v) * 100) / 100;
  // Frameworks add invisible shadow layers. Keep only the ones that draw something.
  const shadows = (value) => {
    const layers = value === "none" ? [] : colorsIn(value).split(/, (?=#|transparent|rgb)/);
    return layers.filter((l) => !l.startsWith("transparent") && !/^\S+(?: \d+%)? 0px 0px 0px 0px(?: inset)?$/.test(l)).join(", ") || "none";
  };
  const box = (values) => {
    const v = values.map((x) => `${px(x)}`);
    if (v.every((x) => parseFloat(x) >= 9999)) return "full";
    if (v.every((x) => x === v[0])) return v[0];
    return v[0] === v[2] && v[1] === v[3] ? `${v[0]} ${v[1]}` : v.join(" ");
  };
  const look = (el, cs) => {
    const side = ["Top", "Right", "Bottom", "Left"];
    const drawn = side.filter((s) => px(cs[`border${s}Width`]) > 0 && cs[`border${s}Style`] !== "none" && color(cs[`border${s}Color`]));
    return {
      background: cs.backgroundImage !== "none" && cs.backgroundImage.includes("gradient") ? colorsIn(cs.backgroundImage) : color(cs.backgroundColor) ?? "none",
      text: color(cs.color),
      border: drawn.length ? `${px(cs[`border${drawn[0]}Width`])}px ${cs[`border${drawn[0]}Style`]} ${color(cs[`border${drawn[0]}Color`])}${drawn.length < 4 ? ` (${drawn.join(", ").toLowerCase()})` : ""}` : "none",
      radius: box([cs.borderTopLeftRadius, cs.borderTopRightRadius, cs.borderBottomRightRadius, cs.borderBottomLeftRadius].map((r) => (r.includes("%") ? `${(parseFloat(r) / 100) * el.offsetWidth}` : r))),
      padding: box(side.map((s) => cs[`padding${s}`])),
      font: `${cs.fontFamily.split(",")[0].replace(/["']/g, "")} ${cs.fontWeight} ${px(cs.fontSize)}/${cs.lineHeight === "normal" ? "normal" : px(cs.lineHeight)}`,
      shadow: shadows(cs.boxShadow),
      outline: cs.outlineStyle === "none" || px(cs.outlineWidth) === 0 ? "none" : `${px(cs.outlineWidth)}px ${cs.outlineStyle} ${color(cs.outlineColor)} offset ${px(cs.outlineOffset)}`,
      opacity: cs.opacity, decoration: cs.textDecorationLine, transform: cs.transform, cursor: cs.cursor,
    };
  };
  window.__dnaLook = (id) => {
    const el = document.querySelector(`[data-dna="${id}"]`);
    return el && look(el, getComputedStyle(el));
  };
  const everything = [];
  const walk = (root) => {
    for (const el of root.querySelectorAll("*")) {
      if (everything.length >= 25000) return;
      everything.push(el);
      if (el.shadowRoot) walk(el.shadowRoot);
    }
  };
  walk(document);
  const components = new Map();
  let nextId = 0;
  for (const el of everything) {
    if (/^(SCRIPT|STYLE|META|LINK|HEAD|TITLE|NOSCRIPT|TEMPLATE|BR)$/.test(el.tagName)) continue;
    const rect = el.getBoundingClientRect();
    const cs = getComputedStyle(el);
    if (rect.width < 1 || rect.height < 1 || cs.visibility === "hidden" || cs.opacity === "0") continue;
    const area = rect.width * rect.height;
    const own = [...el.childNodes].filter((n) => n.nodeType === 3).map((n) => n.textContent.trim()).join(" ").trim();
    const svg = el.namespaceURI?.endsWith("svg");
    if (svg) {
      if (cs.fill !== "none") add("icon", color(cs.fill));
      if (cs.stroke !== "none") {
        add("icon", color(cs.stroke));
        add("iconStroke", String(px(cs.strokeWidth)));
      }
      if (el.tagName.toLowerCase() === "svg") add("iconSize", `${Math.round(rect.width)}x${Math.round(rect.height)}`);
      continue;
    }
    if (el.placeholder && !el.value) add("text", color(getComputedStyle(el, "::placeholder").color), el.placeholder.length, `placeholder: ${el.placeholder.slice(0, 40)}`);
    if (own) {
      add("text", color(cs.color), own.length, own.slice(0, 50));
      const family = cs.fontFamily.replace(/["']/g, "").split(",").slice(0, 3).map((f) => f.trim()).join(", ");
      const extras = [
        cs.letterSpacing !== "normal" && `letter-spacing ${px(cs.letterSpacing)}px`,
        cs.textTransform !== "none" && cs.textTransform,
        cs.fontStyle !== "normal" && cs.fontStyle,
      ].filter(Boolean).join(", ");
      const line = cs.lineHeight === "normal" ? "normal" : px(cs.lineHeight);
      const tag = el.closest("h1,h2,h3,h4,h5,h6,p,a,button,label,li,td,th,input,code")?.tagName.toLowerCase() ?? el.tagName.toLowerCase();
      add("type", `${px(cs.fontSize)}px / ${line} / ${cs.fontWeight} / ${family}${extras ? ` / ${extras}` : ""}`, own.length, `${tag}: ${own.slice(0, 50)}`);
    }
    const style = look(el, cs);
    if (style.background !== "none") add(style.background.includes("gradient") ? "gradient" : "background", style.background, area);
    if (style.border !== "none") add("border", style.border);
    if (style.outline !== "none" && el !== document.activeElement) add("border", `outline ${style.outline}`);
    const visibleBox = style.background !== "none" || style.border !== "none" || style.shadow !== "none" || /^(IMG|VIDEO)$/.test(el.tagName) || cs.overflow === "hidden";
    if (visibleBox && style.radius !== "0") add("radius", style.radius === "full" || parseFloat(style.radius) >= Math.min(rect.width, rect.height) / 2 - 0.5 ? "full" : style.radius);
    if (style.shadow !== "none") add("shadow", style.shadow);
    if (cs.textShadow !== "none") add("textShadow", colorsIn(cs.textShadow));
    if (cs.backdropFilter && cs.backdropFilter !== "none") add("backdrop", cs.backdropFilter);
    for (const s of ["Top", "Right", "Bottom", "Left"]) {
      if (px(cs[`padding${s}`]) > 0) add("padding", String(px(cs[`padding${s}`])));
      if (/Top|Bottom/.test(s) && px(cs[`margin${s}`]) > 0) add("margin", String(px(cs[`margin${s}`])));
    }
    if (/flex|grid/.test(cs.display)) {
      if (px(cs.rowGap) > 0) add("gap", String(px(cs.rowGap)));
      if (px(cs.columnGap) > 0 && cs.columnGap !== cs.rowGap) add("gap", String(px(cs.columnGap)));
      if (cs.display.includes("grid")) add("grid", `${cs.gridTemplateColumns.split(" ").length} columns, gap ${px(cs.rowGap) || 0}/${px(cs.columnGap) || 0}, width ${Math.round(rect.width)}`);
    }
    if (cs.maxWidth !== "none" && cs.maxWidth.endsWith("px") && px(cs.maxWidth) >= 320) add("maxWidth", String(px(cs.maxWidth)));
    const durations = cs.transitionDuration.split(", ");
    if (durations.some((d) => parseFloat(d) > 0)) {
      const curves = cs.transitionTimingFunction.split(/, (?=[a-z])/);
      durations.forEach((d, i) => parseFloat(d) > 0 && add("transition", `${d} ${curves[i % curves.length]}`));
    }
    if (cs.animationName !== "none") add("animation", `${cs.animationName} ${cs.animationDuration} ${cs.animationTimingFunction}`);
    if (rect.width >= innerWidth * 0.9 && /^(fixed|sticky)$/.test(cs.position)) add("bar", `${cs.position}, ${Math.round(rect.height)}px high`);

    const role = el.getAttribute("role");
    let kind = null;
    if (el.tagName === "BUTTON" || role === "button" || (el.tagName === "INPUT" && /^(submit|button)$/.test(el.type))) kind = "button";
    else if (/^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName)) kind = `input ${el.type ?? ""}`.trim();
    else if (role === "tab" || role === "switch" || role === "checkbox" || role === "dialog") kind = role;
    else if (el.tagName === "A") kind = style.padding !== "0" && (style.background !== "none" || style.border !== "none") ? "link button" : own ? "link" : null;
    else if (el.tagName === "TABLE" || el.tagName === "TH") kind = el.tagName.toLowerCase();
    else if (visibleBox && style.radius !== "0" && rect.height <= 34 && el.textContent.trim().length > 0 && el.textContent.trim().length < 28 && el.children.length <= 2) kind = "badge";
    else if (visibleBox && rect.width >= 140 && rect.height >= 60 && rect.width < innerWidth * 0.9 && el.children.length && (style.radius !== "0" || style.shadow !== "none" || (style.border !== "none" && !style.border.includes("(")))) kind = "card";
    if (kind) {
      const key = JSON.stringify([kind, style.background, style.text, style.border, style.radius, style.padding, style.font, style.shadow, style.outline, style.opacity, Boolean(el.disabled)]);
      const found = components.get(key);
      if (found) found.count += 1;
      else if (components.size < 400) {
        const id = String(nextId++);
        el.setAttribute("data-dna", id);
        components.set(key, {
          id, kind, count: 1, label: (el.textContent.trim() || el.getAttribute("aria-label") || el.placeholder || "").replace(/\s+/g, " ").slice(0, 40),
          size: `${Math.round(rect.width)}x${Math.round(rect.height)}`, at: [Math.round(rect.x + scrollX), Math.round(rect.y + scrollY)],
          gap: /flex|grid/.test(cs.display) ? px(cs.columnGap) || 0 : 0, disabled: Boolean(el.disabled), style,
        });
      }
    }
  }
  const root = getComputedStyle(document.documentElement);
  return {
    title: document.title, url: location.href, elements: everything.length,
    page: { background: color(getComputedStyle(document.body).backgroundColor) ?? color(root.backgroundColor) ?? "#FFFFFF", rootFont: root.fontSize },
    colorScheme: document.querySelector('meta[name="color-scheme"]')?.content ?? root.colorScheme,
    fontsLoaded: [...new Set([...document.fonts].filter((f) => f.status === "loaded").map((f) => `${f.family.replace(/["']/g, "")} ${f.weight} ${f.style}`))],
    tally, components: [...components.values()],
    wall: /just a moment|access denied|verify you are human|attention required/i.test(document.title) || (everything.length < 400 && !!document.querySelector('input[type="password"]')),
  };
}

const resolveVariables = (names) => {
  const cs = getComputedStyle(document.documentElement);
  return Object.fromEntries(names.map((n) => [n, cs.getPropertyValue(n).trim()]).filter(([, v]) => v));
};

async function states(page, components) {
  const wanted = components.filter((c) => /button|input|link|tab|card/.test(c.kind) && !c.disabled);
  const picked = [];
  for (const kind of ["button", "link button", "input", "tab", "link", "card"]) {
    picked.push(...wanted.filter((c) => c.kind === kind || (kind === "input" && c.kind.startsWith("input"))).sort((a, b) => b.count - a.count).slice(0, kind === "button" ? 10 : 5));
  }
  await page.run(() => {
    const style = document.createElement("style");
    style.textContent = "*,*::before,*::after{transition:none!important;animation:none!important}";
    document.head.append(style);
  });
  await page.send("DOM.enable");
  await page.send("CSS.enable");
  const { root } = await page.send("DOM.getDocument", { depth: 0 });
  for (const component of picked) {
    const { nodeId } = await page.send("DOM.querySelector", { nodeId: root.nodeId, selector: `[data-dna="${component.id}"]` });
    if (!nodeId) continue; // inside a shadow root
    const force = (forcedPseudoClasses) => page.send("CSS.forcePseudoState", { nodeId, forcedPseudoClasses });
    const read = () => page.run((id) => window.__dnaLook(id), component.id);
    const base = await read();
    component.states = {};
    for (const [name, classes] of [["hover", ["hover"]], ["focus", ["focus", "focus-visible"]], ["active", ["hover", "active"]]]) {
      if (component.kind === "card" && name !== "hover") continue;
      await force(classes);
      const now = await read();
      const changed = Object.fromEntries(Object.entries(now).filter(([k, v]) => v !== base[k] && k !== "cursor"));
      if (Object.keys(changed).length) component.states[name] = changed;
      await force([]);
    }
  }
}

const top = (table = {}, limit, by = "n") => Object.entries(table).sort((a, b) => b[1][by] - a[1][by]).slice(0, limit);

function digest(view) {
  const { tally: t } = view.data;
  const out = [`\n# ${view.name}: ${view.data.title || "untitled"}`, `page background ${view.data.page.background}, root font ${view.data.page.rootFont}, ${view.data.elements} elements, screenshot ${view.shot}`];
  const list = (title, table, limit, by = "n") => {
    const rows = top(table, limit, by);
    if (rows.length) out.push(`\n## ${title}`, ...rows.map(([k, v]) => `${k}  x${v.n}${v.sample ? `  "${v.sample}"` : ""}`));
  };
  const line = (title, table, limit) => {
    const rows = top(table, limit);
    if (rows.length) out.push(`${title}: ${rows.map(([k, v]) => `${k} x${v.n}`).join("; ")}`);
  };
  list("Text colours", t.text, 16, "weight");
  list("Backgrounds, largest first", t.background, 20, "weight");
  list("Gradients", t.gradient, 8);
  list("Borders", t.border, 14);
  list("Icon colours", t.icon, 8);
  list("Type styles: size / line-height / weight / family", t.type, 28, "weight");
  list("Shadows", t.shadow, 10);
  out.push("\n## Scales");
  line("radius", t.radius, 14);
  line("padding", t.padding, 20);
  line("gap", t.gap, 14);
  line("vertical margin", t.margin, 14);
  line("max-width", t.maxWidth, 8);
  line("grids", t.grid, 8);
  line("bars", t.bar, 4);
  line("icon size", t.iconSize, 8);
  line("icon stroke", t.iconStroke, 5);
  line("transitions", t.transition, 8);
  line("animations", t.animation, 8);
  line("backdrop", t.backdrop, 4);
  const shown = [...view.data.components].sort((a, b) => b.count - a.count);
  const kinds = {};
  out.push("\n## Components");
  for (const c of shown) {
    kinds[c.kind] = (kinds[c.kind] ?? 0) + 1;
    if (kinds[c.kind] > (c.kind === "button" ? 10 : 6)) continue;
    const s = c.style;
    out.push(`${c.kind} x${c.count} "${c.label}" ${c.size} at ${c.at.join(",")}${c.disabled ? " DISABLED" : ""}: bg ${s.background}; text ${s.text}; border ${s.border}; radius ${s.radius}; padding ${s.padding}${c.gap ? `; gap ${c.gap}` : ""}; font ${s.font}; shadow ${s.shadow}${s.outline !== "none" ? `; outline ${s.outline}` : ""}${s.opacity !== "1" ? `; opacity ${s.opacity}` : ""}`);
    for (const [name, change] of Object.entries(c.states ?? {})) out.push(`    ${name}: ${Object.entries(change).map(([k, v]) => `${k} ${v}`).join("; ")}`);
  }
  return out.join("\n");
}

async function extract(target, options) {
  mkdirSync(options.out, { recursive: true });
  const sizes = options.viewports.split(",").map((v) => v.split("x").map(Number));
  if (sizes.some((s) => s.length !== 2 || s.some((n) => !(n > 0)))) throw new Error("--viewports needs sizes such as 1440x900,390x844");
  const browser = await openBrowser();
  try {
    const page = await browser.page();
    const sheets = new Map();
    page.on("CSS.styleSheetAdded", ({ header }) => sheets.set(header.styleSheetId, header));
    await page.send("DOM.enable");
    await page.send("CSS.enable");
    const views = [];
    const jobs = sizes.map(([width, height], i) => ({ width, height, dark: false, first: i === 0 }));
    if (options.dark) jobs.push({ width: sizes[0][0], height: sizes[0][1], dark: true });
    let css = null;
    for (const job of jobs) {
      sheets.clear();
      const name = `${job.width}px${job.dark ? " dark" : ""}`;
      const status = await visit(page, target, { ...job, mobile: job.width < 600, wait: options.wait });
      if (status >= 400) throw new Error(`${target} answered with HTTP ${status}, so there is no real page to measure.`);
      const shot = join(options.out, `${name.replace(" ", "-")}.png`);
      await screenshot(page, shot, { full: true, ...job });
      const data = await page.run(collect);
      if (data.wall) console.log(`WARNING ${name}: this looks like a login or bot-check page, so it may not be the design that was meant.`);
      if (job.first) {
        const texts = [];
        for (const id of sheets.keys()) {
          const sheet = await page.send("CSS.getStyleSheetText", { styleSheetId: id }).catch(() => null);
          if (sheet) texts.push(sheet.text);
        }
        css = summarize(texts.join("\n"));
        css.resolved = await page.run(resolveVariables, [...new Set(css.variables.map((v) => v.name).filter((n) => n.startsWith("--")))].slice(0, 1500));
      }
      if (job.first || job.dark) await states(page, data.components);
      views.push({ name, dark: job.dark, shot, data });
    }
    const light = views[0];
    const dark = views.find((v) => v.dark);
    const same = dark && JSON.stringify(Object.keys(dark.data.tally.background ?? {}).sort()) === JSON.stringify(Object.keys(light.data.tally.background ?? {}).sort());
    writeFileSync(join(options.out, "web.json"), JSON.stringify({ css, views }, null, 1));
    for (const view of views) {
      if (view === dark && same) console.log("\n# Dark mode: the page does not change with the system dark setting.");
      else console.log(digest(view));
    }
    console.log("\n# Declared in the stylesheets");
    const seen = new Map();
    for (const v of css.variables) {
      const row = seen.get(v.name) ?? [];
      if (row.length < 3 && !row.some((r) => r.value === v.value)) row.push(v);
      seen.set(v.name, row);
    }
    console.log(`\n## Custom properties (${seen.size}; first 150)`);
    for (const [name, rows] of [...seen].slice(0, 150)) console.log(`${name}: ${rows.map((r) => `${r.value.slice(0, 90)}${/^:root$/.test(r.where) ? "" : ` [${r.where.slice(0, 50)}]`}`).join(" | ")}`);
    console.log("\nfonts loaded:", light.data.fontsLoaded.join("; ") || "none, so system fonts are in use");
    console.log("breakpoints:", Object.entries(css.breakpoints).sort((a, b) => b[1] - a[1]).slice(0, 14).map(([k, n]) => `${k} x${n}`).join("; ") || "none");
    console.log("keyframes:", css.keyframes.slice(0, 30).join(", ") || "none");
    console.log("\nFull data:", join(options.out, "web.json"));
  } finally {
    await browser.close();
  }
}

async function shot(target, out, options) {
  const browser = await openBrowser();
  try {
    const page = await browser.page();
    const size = { width: Number(options.width), height: Number(options.height) };
    const status = await visit(page, target, { ...size, scale: Number(options.scale), wait: 400 });
    if (status >= 400) throw new Error(`${target} answered with HTTP ${status}.`);
    await screenshot(page, out, { ...size, full: options.full, selector: options.selector });
    console.log(out);
  } finally {
    await browser.close();
  }
}

async function fonts(text, options) {
  mkdirSync(options.out, { recursive: true });
  const families = options.fonts.split(",").map((f) => f.trim()).filter((f) => /^[\w .-]+$/.test(f));
  const weights = options.weights.split(",").map(Number).filter((w) => w >= 100 && w <= 1000);
  const browser = await openBrowser();
  try {
    const page = await browser.page();
    await page.send("Emulation.setDeviceMetricsOverride", { width: 4000, height: 400, deviceScaleFactor: 1, mobile: false });
    const frame = await page.send("Page.getFrameTree");
    await page.send("Page.setDocumentContent", { frameId: frame.frameTree.frame.id, html: '<body style="margin:0;background:#fff"><span id="t" style="position:absolute;left:40px;top:60px;white-space:pre;color:#000"></span>' });
    const results = [];
    for (const font of families) {
      // Only the font name goes to Google Fonts, never the text.
      const ready = await page.run(async (name, list) => {
        const width = (family) => {
          const c = document.createElement("canvas").getContext("2d");
          c.font = `80px ${family}`;
          return c.measureText("mmmwwwiiillQRagy0158").width;
        };
        const local = ["serif", "monospace"].every((base) => width(`"${name}", ${base}`) !== width(base));
        if (local) return true;
        const link = Object.assign(document.createElement("link"), { rel: "stylesheet", href: `https://fonts.googleapis.com/css2?family=${encodeURIComponent(name).replace(/%20/g, "+")}:wght@${[...list].sort((a, b) => a - b).join(";")}&display=block` });
        const linked = new Promise((done) => ((link.onload = () => done(true)), (link.onerror = () => done(false))));
        document.head.append(link);
        if (!(await Promise.race([linked, new Promise((r) => setTimeout(() => r(false), 8000))]))) return false;
        const loaded = await Promise.race([Promise.all(list.map((w) => document.fonts.load(`${w} 80px "${name}"`).catch(() => []))), new Promise((r) => setTimeout(() => r([]), 8000))]);
        return loaded.some((f) => f.length > 0);
      }, font, weights);
      for (const weight of weights) {
        const item = { font, weight, size: 120, loaded: ready, file: `${font.replace(/\W+/g, "-")}-${weight}.png` };
        if (ready) {
          const clip = await page.run(async (value, name, w) => {
            const el = document.getElementById("t");
            el.textContent = value;
            el.style.font = `${w} 120px/1.5 "${name}"`;
            await document.fonts.ready;
            return { x: 0, y: 0, width: Math.ceil(el.getBoundingClientRect().width) + 100, height: 320 };
          }, text, font, weight);
          const { data } = await page.send("Page.captureScreenshot", { format: "png", captureBeyondViewport: true, clip: { ...clip, scale: 1 } });
          writeFileSync(join(options.out, item.file), Buffer.from(data, "base64"));
        }
        results.push(item);
      }
    }
    console.log(JSON.stringify(results));
  } finally {
    await browser.close();
  }
}

function parse(argv) {
  const words = [];
  const flags = { viewports: "1440x900,390x844", dark: true, wait: 1500, width: 1440, height: 900, scale: 1, full: false, weights: "400,700" };
  for (let i = 0; i < argv.length; i++) {
    if (argv[i] === "--no-dark") flags.dark = false;
    else if (argv[i] === "--full") flags.full = true;
    else if (argv[i].startsWith("--")) flags[argv[i].slice(2)] = argv[++i];
    else words.push(argv[i]);
  }
  flags.wait = Number(flags.wait);
  return { words, flags };
}

const { words: [command, target, out], flags } = parse(process.argv.slice(2));
try {
  if (command === "extract" && target && flags.out) await extract(target, flags);
  else if (command === "shot" && target && out) await shot(target, out, flags);
  else if (command === "fonts" && target && flags.out && flags.fonts) await fonts(target, flags);
  else throw new Error("Usage: web.mjs extract <url|file> --out DIR | shot <url|file> OUT.png | fonts \"text\" --fonts A,B --out DIR");
} catch (error) {
  console.error(`ERROR ${error.message}`);
  process.exitCode = 1;
}
