// The function you call, and the in-memory counters behind it.
import { realpathSync } from "node:fs";
import { isAbsolute, relative, sep } from "node:path";
import { fileURLToPath } from "node:url";
import { inspect } from "node:util";

import { AssumptionBroken, evaluate } from "./evaluate.js";
import * as store from "./store.js";

const FLUSH_MS = 5000;
const MAX_CLAIMS = 2000;
const MAX_SITES = 5000;

const flag = (name) => /^(1|true|yes|on)$/i.test((process.env[name] ?? "").trim());

let enabled = !flag("FARZET_OFF");
let strict = flag("FARZET_STRICT");
let examples = flag("FARZET_EXAMPLES");
let root;
let folder;
let pending = new Map();
let nextFlush = 0;
let timer;
let warned = false;
const known = new Set();
const broken = new Set();
const sites = new Map();

/**
 * Record whether an assumption holds right now, and return the answer.
 * Never throws, unless strict mode is on.
 */
export function farzet(claim, holds, options) {
  const { ok, error } = evaluate(holds);
  if (enabled) {
    try {
      record(callSite(), String(claim), ok, error, options);
    } catch {
      // bookkeeping must never break the host program
    }
    if (!ok && strict) throw new AssumptionBroken(String(claim), { cause: error });
  }
  return ok;
}

function locate() {
  root ??= store.findRoot();
  folder ??= store.dataDir(root);
}

/** The file, line and function that called farzet(). */
function callSite() {
  const limit = Error.stackTraceLimit;
  const holder = {};
  Error.stackTraceLimit = 1;
  try {
    Error.captureStackTrace(holder, farzet);
    // Reading the stack formats it, which must happen while the limit is ours.
    const stack = String(holder.stack);
    let site = sites.get(stack);
    if (!site) {
      if (sites.size >= MAX_SITES) sites.clear();
      sites.set(stack, (site = parseSite(stack)));
    }
    return site;
  } finally {
    Error.stackTraceLimit = limit;
  }
}

function parseSite(stack) {
  locate();
  const frame = stack.split("\n").map((line) => line.trim()).findLast((l) => l.startsWith("at "));
  const match = /^at (?:(.*?) \()?(.+?):(\d+):\d+\)?$/.exec(frame ?? "");
  if (!match) return { file: "<unknown>", line: 0, name: "" };
  const name = (match[1] ?? "").replace(/^(async|new) /, "").replace(/ \[as .*\]$/, "");
  return {
    file: relativeFile(match[2]),
    line: Number(match[3]),
    name: name.includes("<anonymous>") ? "" : name,
  };
}

function relativeFile(file) {
  if (file.startsWith("file://")) file = fileURLToPath(file);
  if (!isAbsolute(file)) return file;
  try {
    file = realpathSync(file);
  } catch {
    // with source maps the original file may not be here
  }
  const inside = relative(root, file);
  const outside = inside === ".." || inside.startsWith(`..${sep}`) || isAbsolute(inside);
  return (outside ? file : inside).split(sep).join("/");
}

function record(site, claim, ok, error, options) {
  const key = `${site.file}\0${claim}`;
  if (!known.has(key)) {
    if (known.size >= MAX_CLAIMS) return warnFull();
    known.add(key);
  }
  const now = Date.now() / 1000;
  let item = pending.get(key);
  if (!item) {
    item = {
      file: store.clean(site.file), claim: store.clean(claim),
      line: site.line, function: store.clean(site.name), because: null,
      checks: 0, broken: 0, errors: 0, last_error: null,
      first_checked: now, last_checked: now, first_broken: null, last_broken: null,
      examples: [],
    };
    pending.set(key, item);
  }
  item.checks += 1;
  item.last_checked = now;
  if (options?.because != null) item.because = store.clean(options.because);
  if (!ok) {
    item.broken += 1;
    item.line = site.line;
    item.function = store.clean(site.name);
    item.first_broken ??= now;
    item.last_broken = now;
    if (error) {
      item.errors += 1;
      item.last_error = store.clean(error?.name ?? typeof error); // messages may hold data
    }
    if (examples && options?.example !== undefined) {
      item.examples.push(store.clean(inspect(options.example, { depth: 2, breakLength: Infinity })));
      item.examples = item.examples.slice(-store.MAX_EXAMPLES);
    }
  }
  if (!ok && !broken.has(key)) {
    broken.add(key);
    write(250);
  } else if (performance.now() >= nextFlush) {
    write(250);
  } else if (!timer) {
    timer = setTimeout(() => {
      timer = undefined;
      write(250);
    }, FLUSH_MS);
    timer.unref?.();
  }
}

function warnFull() {
  if (warned) return;
  warned = true;
  process.emitWarning(
    `farzet: more than ${MAX_CLAIMS} different claims, ignoring new ones. ` +
      "Use a fixed string as the claim and pass values with { example }.",
  );
}

function write(timeout) {
  nextFlush = performance.now() + FLUSH_MS;
  if (pending.size === 0) return true;
  try {
    locate();
    store.write(folder, pending.values(), timeout);
    pending = new Map();
    return true;
  } catch {
    return false; // keep the counts and try again later
  }
}

process.on("exit", () => write(2000));

/** Write counts to disk now. Returns false if that was not possible. */
export function flush() {
  return write(2000);
}

/** Override the environment settings from code. */
export function configure(settings) {
  if (settings.root !== undefined) {
    flush();
    root = realpathSync(settings.root);
    folder = store.dataDir(root);
    sites.clear();
  }
  enabled = settings.enabled ?? enabled;
  strict = settings.strict ?? strict;
  examples = settings.examples ?? examples;
}

export { farzet as assume, AssumptionBroken };
