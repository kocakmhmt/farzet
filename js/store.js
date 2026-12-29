// Where assumptions live on disk. src/farzet/_store.py reads the same files.
import { createHash, randomBytes } from "node:crypto";
import {
  existsSync, mkdirSync, readFileSync, readdirSync, realpathSync, renameSync,
  rmdirSync, statSync, writeFileSync,
} from "node:fs";
import { dirname, join, resolve } from "node:path";

export const JS_NAME = "js.json";
export const MAX_EXAMPLES = 3;
const MAX_TEXT = 200;
const FORMAT = 1;

/** One line, bounded length: safe to print in a report. */
export function clean(text) {
  const line = String(text).replace(/[\p{C}\p{Z}]+/gu, " ").trim();
  const chars = Array.from(line);
  return chars.length <= MAX_TEXT ? line : chars.slice(0, MAX_TEXT - 1).join("") + "…";
}

/** The git repository, else the nearest package, else the start directory itself. */
export function findRoot(start = process.cwd()) {
  start = realpathSync(start);
  for (const markers of [[".git"], ["pyproject.toml", "package.json"]]) {
    for (let folder = start; ; folder = dirname(folder)) {
      if (markers.some((marker) => existsSync(join(folder, marker)))) return folder;
      if (folder === dirname(folder)) break;
    }
  }
  return start;
}

export function dataDir(root) {
  return process.env.FARZET_DIR ? resolve(process.env.FARZET_DIR) : join(root, ".farzet");
}

export function idOf(item) {
  return createHash("sha256").update(`${item.file}\0${item.claim}`).digest("hex").slice(0, 8);
}

export function keyOf(item) {
  return `${item.file}\0${item.claim}`;
}

/** Add up two records of the same claim. */
export function merge(old, now) {
  const latest = (now.last_broken ?? 0) >= (old.last_broken ?? 0) ? now : old;
  const breaks = [old.first_broken, now.first_broken].filter((time) => time != null);
  return {
    ...latest,
    because: now.because ?? old.because,
    checks: old.checks + now.checks,
    broken: old.broken + now.broken,
    errors: old.errors + now.errors,
    last_error: now.last_error ?? old.last_error,
    first_checked: Math.min(old.first_checked, now.first_checked),
    last_checked: Math.max(old.last_checked, now.last_checked),
    first_broken: breaks.length ? Math.min(...breaks) : null,
    examples: [...old.examples, ...now.examples].slice(-MAX_EXAMPLES),
    seen_in: [...new Set([...(old.seen_in ?? []), ...(now.seen_in ?? [])])],
  };
}

function combine(items) {
  const found = new Map();
  for (const item of items) {
    const key = keyOf(item);
    found.set(key, found.has(key) ? merge(found.get(key), item) : item);
  }
  return [...found.values()];
}

export function prepare(folder) {
  if (existsSync(folder)) return;
  mkdirSync(folder, { recursive: true });
  writeFileSync(join(folder, ".gitignore"), "*\n");
}

export function dump(items, head = {}) {
  const assumptions = items.map(({ seen_in, ...row }) => row);
  return JSON.stringify({ farzet: FORMAT, ...head, assumptions }, null, 1) + "\n";
}

/** Read a summary, trusting nothing in it. */
export function parse(text) {
  const data = JSON.parse(text);
  if (data?.farzet !== FORMAT || !Array.isArray(data.assumptions)) {
    throw new Error("not a farzet summary, or made by a newer version");
  }
  return { head: data, items: data.assumptions.map(parseItem) };
}

function parseItem(row) {
  const text = (name) => {
    if (typeof row?.[name] !== "string") throw new Error("not a complete farzet summary");
    return clean(row[name]);
  };
  const number = (name) => {
    if (!Number.isFinite(row?.[name])) throw new Error("not a complete farzet summary");
    return row[name];
  };
  const optional = (read, name) => (row?.[name] == null ? null : read(name));
  return {
    file: text("file"), claim: text("claim"), line: number("line"), function: text("function"),
    because: optional(text, "because"),
    checks: number("checks"), broken: number("broken"), errors: number("errors"),
    last_error: optional(text, "last_error"),
    first_checked: number("first_checked"), last_checked: number("last_checked"),
    first_broken: optional(number, "first_broken"), last_broken: optional(number, "last_broken"),
    examples: Array.isArray(row.examples) ? row.examples.map(clean).slice(-MAX_EXAMPLES) : [],
  };
}

function load(path) {
  try {
    return parse(readFileSync(path, "utf8"));
  } catch (error) {
    throw new Error(`${path} cannot be read: ${error.message}`, { cause: error });
  }
}

function replaceFile(path, text) {
  const temporary = `${path}.${process.pid}.${randomBytes(4).toString("hex")}.tmp`;
  writeFileSync(temporary, text);
  renameSync(temporary, path);
}

const STALE_MS = 10_000;

function withLock(folder, timeout, work) {
  const lock = join(folder, "js.lock");
  const deadline = performance.now() + timeout;
  for (;;) {
    try {
      mkdirSync(lock);
      break;
    } catch (error) {
      // Windows reports EPERM while another process is removing the folder.
      const taken = error.code === "EEXIST" ||
        (error.code === "EPERM" && process.platform === "win32");
      if (!taken) throw error;
    }
    if (removeIfStale(lock)) continue;
    if (performance.now() >= deadline) throw new Error(`${lock} is taken`);
    Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 5);
  }
  try {
    return work();
  } finally {
    rmdirSync(lock);
  }
}

function removeIfStale(lock) {
  try {
    if (Date.now() - statSync(lock).mtimeMs < STALE_MS) return false;
    const dead = `${lock}.${randomBytes(4).toString("hex")}`;
    renameSync(lock, dead); // only one process can win this
    rmdirSync(dead);
    return true;
  } catch {
    return false;
  }
}

/** Add a batch of counts. Throws if it cannot. */
export function write(folder, batch, timeout) {
  prepare(folder);
  const path = join(folder, JS_NAME);
  withLock(folder, timeout, () => {
    const old = existsSync(path) ? load(path).items : [];
    replaceFile(path, dump(combine([...old, ...batch])));
  });
}

/** What JavaScript programs recorded in this copy of the project. */
export function readLocal(folder) {
  const path = join(folder, JS_NAME);
  return existsSync(path) ? load(path).items : [];
}

function importedFiles(folder) {
  const imported = join(folder, "imported");
  if (!existsSync(imported)) return [];
  return readdirSync(imported).filter((name) => name.endsWith(".json")).sort()
    .map((name) => join(imported, name));
}

/** Everything known, imported summaries included, most often broken first. */
export function read(folder) {
  const items = readLocal(folder);
  for (const path of importedFiles(folder)) {
    const summary = load(path);
    items.push(...summary.items.map((a) => ({ ...a, seen_in: [clean(summary.head.name)] })));
  }
  return combine(items).sort((a, b) =>
    b.broken - a.broken || (a.file < b.file ? -1 : a.file > b.file ? 1 : a.line - b.line));
}

export function remove(folder, items) {
  const keys = new Set(items.map(keyOf));
  const rewrite = (path) => {
    const { head, items: old } = load(path);
    const kept = old.filter((item) => !keys.has(keyOf(item)));
    if (kept.length === old.length) return;
    replaceFile(path, dump(kept, head.id ? { id: head.id, name: head.name } : {}));
  };
  const own = join(folder, JS_NAME);
  if (existsSync(own)) withLock(folder, 5000, () => rewrite(own));
  importedFiles(folder).forEach(rewrite);
}

/** This copy's counts as text for `farzet import` elsewhere. */
export function exportSummary(folder, name, examples) {
  prepare(folder);
  const idFile = join(folder, "id");
  if (!existsSync(idFile)) writeFileSync(idFile, randomBytes(8).toString("hex"));
  const id = readFileSync(idFile, "utf8").trim();
  const items = readLocal(folder).map((a) => (examples ? a : { ...a, examples: [] }));
  return dump(items, { id, name: clean(name ?? `copy ${id.slice(0, 6)}`) });
}

/** Store a summary, replacing an earlier one from the same copy. */
export function importSummary(folder, text, under = "") {
  const { head, items } = parse(text);
  if (!/^[0-9a-f]{16}$/.test(head.id)) throw new Error("not made by `farzet export`");
  const prefix = under.replaceAll("\\", "/").replace(/^\/+|\/+$/g, "");
  const placed = prefix ? items.map((a) => ({ ...a, file: `${prefix}/${a.file}` })) : items;
  const name = clean(head.name ?? head.id);
  prepare(folder);
  mkdirSync(join(folder, "imported"), { recursive: true });
  replaceFile(join(folder, "imported", `${head.id}.json`), dump(placed, { id: head.id, name }));
  return { name, count: items.length };
}
