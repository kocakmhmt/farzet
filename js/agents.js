// Teach coding agents to use farzet: `farzet init`. Same result as _agents.py.
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const GUIDE = readFileSync(new URL("../src/farzet/guide.md", import.meta.url), "utf8")
  .replaceAll("\r\n", "\n");

const SKILL = `---
name: farzet
description: Use when writing or changing Python, JavaScript or TypeScript that relies on an unverified assumption about data, users, or external systems, and when farzet reports a broken assumption.
---

# Recording assumptions with farzet

${GUIDE}`;

const START = "<!-- farzet:start -->";
const END = "<!-- farzet:end -->";

/** Set up this project. Safe to run again. Returns what was written. */
export function init(root) {
  const cli = fileURLToPath(new URL("./cli.js", import.meta.url));
  if (/[\\/]_npx[\\/]/.test(cli)) {
    throw new Error("install @kocakmhmt/farzet in this project first, then run `npx farzet init`");
  }
  // Prepare everything first, so a problem leaves the project untouched.
  const files = {
    ".claude/settings.local.json": settingsWithHook(join(root, ".claude/settings.local.json"), cli),
    "AGENTS.md": agentsMd(join(root, "AGENTS.md")),
    ".claude/skills/farzet/SKILL.md": SKILL,
  };
  for (const [name, text] of Object.entries(files)) {
    mkdirSync(dirname(join(root, name)), { recursive: true });
    writeFileSync(join(root, name), text);
  }
  return Object.keys(files);
}

function quote(path) {
  return process.platform === "win32"
    ? `"${path.replaceAll("\\", "/")}"`
    : `'${path.replaceAll("'", `'\\''`)}'`;
}

function settingsWithHook(path, cli) {
  let settings = {};
  if (existsSync(path)) {
    try {
      settings = JSON.parse(readFileSync(path, "utf8"));
    } catch (error) {
      throw new Error(`${path} is not valid JSON, so it was left alone: ${error.message}`);
    }
  }
  const odd = new Error(`${path} has an unexpected structure, so it was left alone`);
  const isObject = (value) => value && typeof value === "object" && !Array.isArray(value);
  if (!isObject(settings)) throw odd;
  settings.hooks ??= {};
  if (!isObject(settings.hooks)) throw odd;
  settings.hooks.SessionStart ??= [];
  const groups = settings.hooks.SessionStart;
  if (!Array.isArray(groups) || !groups.every((g) => Array.isArray(g?.hooks))) throw odd;

  const command = (hook) => String(hook?.command ?? "");
  // The Python command also reads what JavaScript recorded, so its hook covers both.
  if (groups.some((g) => g.hooks.some((h) => command(h).endsWith("-m farzet context")))) {
    return JSON.stringify(settings, null, 2) + "\n";
  }
  const ours = (hook) => /farzet.*cli\.js['"] context$/.test(command(hook));
  for (const group of groups) group.hooks = group.hooks.filter((hook) => !ours(hook));
  settings.hooks.SessionStart = groups.filter((group) => group.hooks.length > 0);
  settings.hooks.SessionStart.push({
    hooks: [{ type: "command", command: `${quote(process.execPath)} ${quote(cli)} context` }],
  });
  return JSON.stringify(settings, null, 2) + "\n";
}

function agentsMd(path) {
  const block = `${START}\n## Assumptions (farzet)\n\n${GUIDE}${END}\n`;
  if (!existsSync(path)) return block;
  const text = readFileSync(path, "utf8");
  const start = text.indexOf(START);
  if (start < 0) return text.trim() ? `${text.replace(/\n+$/, "")}\n\n${block}` : block;
  const end = text.indexOf(END, start);
  if (end < 0) throw new Error(`${path} has ${START} without ${END}, so it was left alone`);
  return text.slice(0, start) + block + text.slice(end + END.length).replace(/^\n+/, "");
}
