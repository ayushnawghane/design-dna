// Small CSS reader shared by web.mjs and code.mjs. Handles nesting, comments, strings and url().

/** Calls visit({ context, selector, prop, value }) for each declaration. */
export function readCss(text, visit) {
  const stack = [];
  let buffer = "";
  const declare = () => {
    const at = buffer.indexOf(":");
    const prop = buffer.slice(0, at).trim();
    if (at > 0 && /^(--[\w-]+|\$[\w-]+|@[\w-]+|-?[a-zA-Z][\w-]*)$/.test(prop)) {
      const rules = stack.filter((s) => !s.startsWith("@"));
      visit({
        context: stack.filter((s) => s.startsWith("@")),
        selector: rules.join(" "),
        prop,
        value: buffer.slice(at + 1).trim(),
      });
    }
    buffer = "";
  };
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (c === "/" && text[i + 1] === "*") {
      const end = text.indexOf("*/", i + 2);
      i = end < 0 ? text.length : end + 1;
    } else if (c === '"' || c === "'") {
      let j = i + 1;
      while (j < text.length && text[j] !== c) j += text[j] === "\\" ? 2 : 1;
      buffer += text.slice(i, j + 1);
      i = j;
    } else if (c === "(" && /url$/i.test(buffer)) {
      const end = text.indexOf(")", i);
      const stop = end < 0 ? text.length : end;
      buffer += text.slice(i, stop + 1);
      i = stop;
    } else if (c === "{") {
      // "#{" is SCSS interpolation, not a block.
      if (buffer.endsWith("#")) {
        const end = text.indexOf("}", i);
        const stop = end < 0 ? text.length : end;
        buffer += text.slice(i, stop + 1);
        i = stop;
        continue;
      }
      stack.push(buffer.trim().replace(/\s+/g, " "));
      buffer = "";
    } else if (c === "}") {
      declare();
      stack.pop();
    } else if (c === ";") {
      declare();
    } else {
      buffer += c;
    }
  }
  declare();
}

/** Tokens, fonts, breakpoints and animations declared in a stylesheet. */
export function summarize(text) {
  const variables = [];
  const faces = [];
  const breakpoints = {};
  const keyframes = new Set();
  let face = null;
  for (const [, query] of text.matchAll(/@(?:media|container)([^{;]+)\{/g)) {
    for (const [, side, value] of query.matchAll(/(min|max)-width\s*:\s*([\d.]+(?:px|r?em))/g)) {
      const key = `${side} ${value}`;
      breakpoints[key] = (breakpoints[key] ?? 0) + 1;
    }
    for (const [, sign, value] of query.matchAll(/width\s*(>=|<=|<|>)\s*([\d.]+(?:px|r?em))/g)) {
      const key = `${sign.startsWith(">") ? "min" : "max"} ${value}`;
      breakpoints[key] = (breakpoints[key] ?? 0) + 1;
    }
  }
  for (const [, name] of text.matchAll(/@(?:-webkit-)?keyframes\s+([\w-]+)/g)) keyframes.add(name);
  readCss(text, ({ context, selector, prop, value }) => {
    if (context.some((c) => c.startsWith("@font-face"))) {
      if (prop === "font-family" || !face) {
        face = {};
        faces.push(face);
      }
      if (["font-family", "font-weight", "font-style"].includes(prop)) face[prop] = value.replace(/["']/g, "");
      if (prop === "src") face.src = value.slice(0, 160);
      return;
    }
    face = null;
    if (/^(--|\$)/.test(prop) && !/^--tw-/.test(prop) && !context.some((c) => c.startsWith("@property"))) {
      variables.push({ name: prop, value, where: [...context, selector].filter(Boolean).join(" ") || "file" });
    }
  });
  return { variables, faces, breakpoints, keyframes: [...keyframes] };
}
