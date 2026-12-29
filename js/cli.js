#!/usr/bin/env node
// The `farzet` command. Prints the same reports as src/farzet/cli.py.
import { spawnSync } from "node:child_process";
import { existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { parseArgs } from "node:util";

import { init } from "./agents.js";
import { goneChecker } from "./source.js";
import * as store from "./store.js";
import { differences, watchId } from "./watch.js";

const CONTEXT_LIMIT = 10;
const DIFFERENCES_LIMIT = 6;
const HELP = `Find out which of your code's assumptions are wrong.

  farzet demo                    see it work, in a few seconds
  farzet init                    teach the coding agents in this project to use farzet
  farzet report                  show recorded assumptions (--broken, --json, --fail)
  farzet context                 short summary for an agent; silent when all is well
  farzet export [FILE]           write a summary to carry to another machine
                                 (--name production, --examples)
  farzet import FILE             take in a summary from another machine
                                 (--under FOLDER, if that program is not at the top)
  farzet clear ID...             forget recorded assumptions (--gone, --all)
`;

class UsageError extends Error {}

const count = (n, word, plural = `${word}s`) => (n === 1 ? `${n} ${word}` : `${n} ${plural}`);
const where = (a) => `${a.file}:${a.line}` + (a.function ? ` in ${a.function}` : "");

function day(stamp) {
  const date = new Date(stamp * 1000);
  const two = (n) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${two(date.getMonth() + 1)}-${two(date.getDate())}`;
}

function renderReport(folder, root, brokenOnly = false) {
  const items = store.read(folder);
  const watches = store.readWatches(folder);
  if (items.length === 0 && watches.length === 0) return "No assumptions recorded yet. Run your program first.";
  const isGone = goneChecker(root);
  const gone = items.filter(isGone);
  const live = items.filter((a) => !gone.includes(a));
  const broken = live.filter((a) => a.broken);
  const out = [];
  for (const a of broken) {
    out.push(`✗ ${a.claim}`);
    out.push(`    broken ${a.broken} of ${count(a.checks, "check")}, ` +
      `first ${day(a.first_broken)}, last ${day(a.last_broken)}`);
    out.push(`    ${where(a)}   id ${store.idOf(a)}`);
    if (a.seen_in?.length) out.push(`    includes counts from: ${a.seen_in.join(", ")}`);
    if (a.because) out.push(`    believed because: ${a.because}`);
    if (a.errors) {
      out.push(`    the check itself raised ${a.last_error} (${count(a.errors, "time")})`);
    }
    if (a.examples.length) out.push(`    examples: ${a.examples.join(", ")}`);
    out.push("");
  }
  const liveWatches = watches.filter((w) => !isGone(w));
  const goneWatches = watches.filter(isGone);
  const changed = liveWatches.filter((w) => differences(w).length);
  for (const w of changed) {
    out.push(`✗ ${w.claim}: later rows differ from the first ${w.baseline.rows}`);
    out.push(...differences(w).map((text) => `    ${text}`));
    out.push(`    out of ${count(w.rest.rows, "later row")}, last ${day(w.last_seen)}`);
    out.push(`    ${where(w)}   id ${watchId(w)}`);
    if (w.seen_in?.length) out.push(`    includes rows from: ${w.seen_in.join(", ")}`);
    out.push("");
  }
  if (!brokenOnly) {
    for (const w of liveWatches.filter((w) => !changed.includes(w))) {
      out.push(`✓ ${w.claim}`, `    ${count(w.baseline.rows + w.rest.rows, "row")} watched, ` +
        `nothing unusual   ${w.file}:${w.line}`, "");
    }
    for (const a of live.filter((a) => !a.broken)) {
      out.push(`✓ ${a.claim}`, `    held in ${count(a.checks, "check")}   ${a.file}:${a.line}`, "");
    }
    if (gone.length || goneWatches.length) {
      out.push("No longer in the code (remove with `farzet clear --gone`):");
      out.push(...[...gone, ...goneWatches].map((a) => `    ${a.claim}   ${a.file}`), "");
    }
  }
  const total = `${count(live.length, "assumption")}, ${broken.length} broken`;
  out.push(liveWatches.length
    ? `${total}; ${count(liveWatches.length, "watch", "watches")}, ${changed.length} changed`
    : total);
  return out.join("\n");
}

function renderContext(folder, root) {
  const isGone = goneChecker(root);
  const broken = store.read(folder).filter((a) => a.broken && !isGone(a));
  const watches = store.readWatches(folder).filter((w) => differences(w).length && !isGone(w));
  if (broken.length === 0 && watches.length === 0) return "";
  const out = [];
  if (broken.length) {
    out.push(`farzet: ${count(broken.length, "assumption")} in this code turned out to be wrong:`);
  }
  for (const a of broken.slice(0, CONTEXT_LIMIT)) {
    out.push(`- "${a.claim}" broken ${a.broken} of ${count(a.checks, "check")}, ` +
      `at ${where(a)} (id ${store.idOf(a)})`);
  }
  if (broken.length > CONTEXT_LIMIT) out.push(`- and ${broken.length - CONTEXT_LIMIT} more`);
  for (const w of watches.slice(0, CONTEXT_LIMIT)) {
    out.push(`farzet: "${w.claim}" read at ${where(w)} no longer look like the first ` +
      `${w.baseline.rows} rows. Of ${w.rest.rows} later rows (id ${watchId(w)}):`);
    const found = differences(w);
    out.push(...found.slice(0, DIFFERENCES_LIMIT).map((text) => `- ${text}`));
    if (found.length > DIFFERENCES_LIMIT) out.push(`- and ${found.length - DIFFERENCES_LIMIT} more`);
  }
  if (watches.length) {
    out.push("Nobody checked whether the code is right for such rows. Look at some of " +
      "them, and at what the code does with them.");
  }
  out.push("Keep this in mind when working on that code, and mention it to the user. " +
    "Details: farzet report");
  return out.join("\n");
}

function demo() {
  const folder = mkdtempSync(join(tmpdir(), "farzet-"));
  try {
    const env = { ...process.env, FARZET_DIR: folder };
    delete env.FARZET_OFF;
    delete env.FARZET_STRICT;
    const script = fileURLToPath(new URL("./demo.js", import.meta.url));
    const { status } = spawnSync(process.execPath, [script], { env, stdio: "inherit" });
    if (status !== 0) return 1;
    console.log(renderReport(folder, fileURLToPath(new URL("..", import.meta.url))));
    return 0;
  } finally {
    rmSync(folder, { recursive: true, force: true });
  }
}

const OPTIONS = {
  report: { broken: "boolean", json: "boolean", fail: "boolean" },
  export: { name: "string", examples: "boolean" },
  import: { under: "string" },
  clear: { gone: "boolean", all: "boolean" },
  context: {}, demo: {}, init: {},
};

function main(argv) {
  const [command, ...rest] = argv;
  if (!command || command === "--help" || command === "-h") {
    console.log(HELP);
    return command ? 0 : 2;
  }
  if (command === "--version") {
    const file = new URL("../package.json", import.meta.url);
    console.log(`farzet ${JSON.parse(readFileSync(file, "utf8")).version}`);
    return 0;
  }
  if (!Object.hasOwn(OPTIONS, command)) throw new UsageError(`unknown command: ${command}`);
  let parsed;
  try {
    const options = Object.fromEntries(
      Object.entries(OPTIONS[command]).map(([name, type]) => [name, { type }]));
    parsed = parseArgs({ args: rest, options, allowPositionals: true });
  } catch (error) {
    throw new UsageError(error.message);
  }
  const { values: flags, positionals } = parsed;
  const most = { export: 1, import: 1, clear: Infinity }[command] ?? 0;
  if (positionals.length > most) throw new UsageError(`unexpected: ${positionals[most]}`);

  const root = store.findRoot();
  const folder = store.dataDir(root);
  if (existsSync(join(folder, "farzet.db")) && ["report", "export", "clear"].includes(command)) {
    console.error("note: Python programs also recorded here. " +
      "This command covers JavaScript only; the Python one covers both.");
  }
  switch (command) {
    case "demo":
      return demo();
    case "init":
      console.log(`Wrote:\n${init(root).map((name) => `  ${name}`).join("\n")}`);
      return 0;
    case "context": {
      const text = renderContext(folder, root);
      if (text) console.log(text);
      return 0;
    }
    case "export": {
      const text = store.exportSummary(folder, flags.name, flags.examples);
      if (!positionals[0] || positionals[0] === "-") process.stdout.write(text);
      else writeFileSync(positionals[0], text);
      return 0;
    }
    case "import": {
      if (!positionals[0]) throw new UsageError("say which file to import");
      const text = readFileSync(positionals[0] === "-" ? 0 : positionals[0], "utf8");
      const { name, count: n } = store.importSummary(folder, text, flags.under);
      console.log(`Imported ${count(n, "assumption")} from ${name}`);
      return 0;
    }
    case "clear":
      return clear(folder, root, positionals, flags);
    default:
      return report(folder, root, flags);
  }
}

function clear(folder, root, ids, flags) {
  if ([ids.length > 0, flags.gone, flags.all].filter(Boolean).length !== 1) {
    throw new UsageError("say what to clear: one or more ids, --gone, or --all");
  }
  let items = store.read(folder);
  let watches = store.readWatches(folder);
  if (flags.gone) {
    items = items.filter(goneChecker(root));
    watches = watches.filter(goneChecker(root));
  }
  if (ids.length) {
    const unknown = ids.filter((id) =>
      !items.some((a) => store.idOf(a) === id) && !watches.some((w) => watchId(w) === id));
    if (unknown.length) throw new UsageError(`unknown id: ${unknown.join(", ")}`);
    items = items.filter((a) => ids.includes(store.idOf(a)));
    watches = watches.filter((w) => ids.includes(watchId(w)));
  }
  if (items.length) store.remove(folder, items);
  // A watch cleared by id keeps what it saw, so the same rows are not reported again.
  store.settleWatches(folder, watches, { forget: ids.length === 0 });
  console.log(`Cleared ${count(items.length + watches.length, "assumption")}`);
  return 0;
}

function report(folder, root, flags) {
  const isGone = goneChecker(root);
  const items = store.read(folder);
  if (flags.json) {
    const shown = items.filter((a) => a.broken || !flags.broken);
    const watches = store.readWatches(folder)
      .map((w) => ({
        id: watchId(w), gone: isGone(w), watch: w.claim, file: w.file, line: w.line,
        first_rows: w.baseline.rows, later_rows: w.rest.rows, differences: differences(w),
      }))
      .filter((w) => w.differences.length || !flags.broken);
    console.log(JSON.stringify(
      [...shown.map((a) => ({ id: store.idOf(a), gone: isGone(a), ...a })), ...watches], null, 2));
  } else {
    console.log(renderReport(folder, root, flags.broken));
  }
  return flags.fail && items.some((a) => a.broken && !isGone(a)) ? 1 : 0;
}

try {
  process.exitCode = main(process.argv.slice(2));
} catch (error) {
  console.error(`farzet: ${error.message}`);
  if (error instanceof UsageError) console.error("Run `farzet --help` for usage.");
  process.exitCode = 2;
}
