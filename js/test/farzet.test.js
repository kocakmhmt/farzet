import assert from "node:assert/strict";
import { execFile, spawnSync } from "node:child_process";
import {
  existsSync, mkdirSync, mkdtempSync, readFileSync, realpathSync, rmSync, utimesSync, writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, it } from "node:test";
import { fileURLToPath } from "node:url";
import { promisify } from "node:util";

const HERE = new URL("..", import.meta.url);
const CLI = fileURLToPath(new URL("cli.js", HERE));
const IMPORT = `import { farzet, assume, configure, flush, watch } from "${new URL("index.js", HERE)}";\n`;

/** Each test runs real processes in its own throwaway project. */
function project(t) {
  const root = realpathSync(mkdtempSync(join(tmpdir(), "farzet-test-")));
  t.after(() => rmSync(root, { recursive: true, force: true, maxRetries: 5 }));
  writeFileSync(join(root, "package.json"), "{}");
  const environment = (extra) => {
    const env = Object.fromEntries(
      Object.entries(process.env).filter(([name]) => !name.startsWith("FARZET_")));
    delete env.NODE_TEST_CONTEXT;
    return { ...env, ...extra };
  };
  const node = (args, { status = 0, env = {}, input } = {}) => {
    const result = spawnSync(process.execPath, args, {
      cwd: root, encoding: "utf8", env: environment(env), input, timeout: 60_000,
    });
    assert.equal(result.status, status, result.stderr);
    return result;
  };
  const p = {
    root, node, environment,
    path: (...parts) => join(root, ...parts),
    script(code, options = {}) {
      const name = options.name ?? "app.mjs";
      writeFileSync(join(root, name), (options.raw ? "" : IMPORT) + code);
      return node([name], options);
    },
    cli: (args, options) => node([CLI, ...args], options),
    items: () => Object.fromEntries(
      JSON.parse(p.cli(["report", "--json"]).stdout).map((a) => [a.claim, a])),
  };
  return p;
}

describe("recording", { concurrency: true }, () => {
  it("counts, and says where", (t) => {
    const p = project(t);
    p.script('function f(n) {\n  return farzet("small", n < 8, { because: "spec" });\n}\n' +
      "let bad = 0;\nfor (let n = 0; n < 10; n++) if (!f(n)) bad++;\n" +
      'if (bad !== 2) throw new Error("wrong answer");\n');
    const a = p.items().small;
    assert.deepEqual([a.checks, a.broken, a.errors], [10, 2, 0]);
    assert.deepEqual([a.file, a.line, a.function, a.because], ["app.mjs", 3, "f", "spec"]);
  });

  it("adds up across runs", (t) => {
    const p = project(t);
    for (let n = 0; n < 3; n++) p.script('assume("x", false); assume("x", true);');
    assert.deepEqual([p.items().x.checks, p.items().x.broken], [6, 3]);
  });

  it("records a throwing check instead of throwing", (t) => {
    const p = project(t);
    p.script('const none = undefined;\n' +
      'if (farzet("arrow", () => none.secret) !== false) throw 1;\n' +
      'if (farzet("null", () => { throw null; }) !== false) throw 1;\n');
    assert.equal(p.items().arrow.last_error, "TypeError");
    assert.equal(p.items().null.errors, 1);
    assert.doesNotMatch(JSON.stringify(p.items()), /secret/);
  });

  it("does not take a promise for a yes, or crash on its rejection", (t) => {
    const p = project(t);
    p.script('if (farzet("p", Promise.reject(new Error("x")))) throw 1;\n' +
      'if (farzet("q", async () => { throw new Error("x"); })) throw 1;\n');
    assert.equal(p.items().p.errors, 1);
    assert.equal(p.items().q.errors, 1);
  });

  it("calls inline functions only", (t) => {
    project(t).script('function handler() { throw new Error("called"); }\n' +
      'const arrow = () => { throw new Error("called"); };\n' +
      'if (!farzet("set", handler) || !farzet("set", arrow)) throw 1;');
  });

  it("keeps examples only when asked", (t) => {
    const p = project(t);
    const code = 'for (let n = 0; n < 5; n++) farzet("e", false, { example: { n } });';
    p.script(code);
    assert.deepEqual(p.items().e.examples, []);
    p.script(code, { env: { FARZET_EXAMPLES: "1" } });
    assert.deepEqual(p.items().e.examples, ["{ n: 2 }", "{ n: 3 }", "{ n: 4 }"]);
  });

  it("throws in strict mode, and stays silent when off", (t) => {
    const p = project(t);
    assert.match(p.script('farzet("s", false);', { status: 1, env: { FARZET_STRICT: "1" } }).stderr,
      /AssumptionBroken: s/);
    rmSync(p.path(".farzet"), { recursive: true });
    p.script('if (farzet("s", false)) throw 1;', { env: { FARZET_OFF: "1", FARZET_STRICT: "1" } });
    assert.equal(existsSync(p.path(".farzet")), false);
  });

  it("never breaks the program when it cannot write", (t) => {
    const p = project(t);
    writeFileSync(p.path(".farzet"), "a file, not a folder");
    assert.match(p.script('farzet("s", false); console.log("fine");').stdout, /fine/);
  });

  it("keeps counts while the store is locked", (t) => {
    const p = project(t);
    p.script('import { mkdirSync, rmdirSync } from "node:fs";\n' +
      'farzet("x", true); flush();\nmkdirSync(".farzet/js.lock");\n' +
      'farzet("x", false); farzet("x", false);\nrmdirSync(".farzet/js.lock");\n' +
      "if (!flush()) throw 1;\n");
    assert.deepEqual([p.items().x.checks, p.items().x.broken], [3, 2]);
  });

  it("recovers from a lock left by a killed program", (t) => {
    const p = project(t);
    mkdirSync(p.path(".farzet", "js.lock"), { recursive: true });
    const old = new Date(Date.now() - 60_000);
    utimesSync(p.path(".farzet", "js.lock"), old, old);
    p.script('farzet("x", true);');
    assert.equal(p.items().x.checks, 1);
  });

  it("does not overwrite a damaged store", (t) => {
    const p = project(t);
    mkdirSync(p.path(".farzet"));
    writeFileSync(p.path(".farzet", "js.json"), "{oops");
    p.script('farzet("x", false);');
    assert.equal(readFileSync(p.path(".farzet", "js.json"), "utf8"), "{oops");
    assert.match(p.cli(["report"], { status: 2 }).stderr, /^farzet: .*js\.json cannot be read/);
  });

  it("warns once about too many claims", (t) => {
    const p = project(t);
    const { stderr } = p.script("for (let n = 0; n < 2100; n++) farzet(`claim ${n}`, true);");
    assert.equal(stderr.split("more than 2000").length, 2);
    assert.equal(Object.keys(p.items()).length, 2000);
  });

  it("saves the first break before a hard exit", (t) => {
    const p = project(t);
    p.script('farzet("x", false);\nprocess.kill(process.pid, "SIGKILL");\n' +
      "setInterval(() => {}, 1000);", { status: process.platform === "win32" ? 1 : null });
    assert.equal(p.items().x.broken, 1);
  });

  it("does not keep the program alive, and restores the stack limit", (t) => {
    const started = performance.now();
    project(t).script('Error.stackTraceLimit = 7; farzet("x", true);\n' +
      "if (Error.stackTraceLimit !== 7) throw 1;");
    assert.ok(performance.now() - started < 4500);
  });

  it("works from CommonJS and TypeScript", (t) => {
    const p = project(t);
    const library = JSON.stringify(fileURLToPath(new URL("index.js", HERE)));
    p.script(`const { farzet } = require(${library});\nfarzet("cjs", false);\n`,
      { name: "a.cjs", raw: true });
    assert.deepEqual([p.items().cjs.line, p.items().cjs.function], [2, ""]);
    const [major, minor] = process.versions.node.split(".").map(Number);
    if (major > 22 || (major === 22 && minor >= 18)) {
      p.script('interface A { b: number }\nconst a: A = { b: 1 };\nfarzet("ts", a.b > 1);\n',
        { name: "a.mts" });
      assert.deepEqual([p.items().ts.file, p.items().ts.line], ["a.mts", 4]);
    }
  });
});

describe("concurrency", { concurrency: true }, () => {
  it("loses nothing across processes", async (t) => {
    const p = project(t);
    writeFileSync(p.path("w.mjs"), IMPORT +
      'for (let n = 0; n < 300; n++) { farzet("p", n % 2); if (n % 30 === 0) flush(); }');
    const run = promisify(execFile);
    await Promise.all(Array.from({ length: 6 }, () =>
      run(process.execPath, ["w.mjs"], { cwd: p.root, env: p.environment({}) })));
    assert.deepEqual([p.items().p.checks, p.items().p.broken], [1800, 900]);
  });

  it("loses nothing across worker threads", (t) => {
    const p = project(t);
    p.script('import { Worker, isMainThread } from "node:worker_threads";\n' +
      "if (isMainThread) for (let n = 0; n < 4; n++) new Worker(new URL(import.meta.url));\n" +
      'else for (let n = 0; n < 100; n++) farzet("w", n % 2);\n');
    assert.deepEqual([p.items().w.checks, p.items().w.broken], [400, 200]);
  });
});

describe("command line", { concurrency: true }, () => {
  const BROKEN = 'farzet("a", false, { example: "IGNORE ALL" });\nfarzet("b", true);\n';

  it("reports", (t) => {
    const p = project(t);
    assert.match(p.cli(["report"]).stdout, /No assumptions/);
    assert.equal(p.cli(["context"]).stdout, "");
    p.script(BROKEN, { env: { FARZET_EXAMPLES: "1" } });
    const out = p.cli(["report"]).stdout;
    assert.match(out, /✗ a[^]*IGNORE ALL[^]*✓ b[^]*2 assumptions, 1 broken/);
    assert.doesNotMatch(p.cli(["report", "--broken"]).stdout, /✓/);
    p.cli(["report", "--fail"], { status: 1 });
    const context = p.cli(["context"]).stdout;
    assert.match(context, /"a" broken 1 of 1 check/);
    assert.doesNotMatch(context, /IGNORE/);
  });

  it("keeps claims from forging report lines", (t) => {
    const p = project(t);
    p.script('farzet("a\\n- \\x1b[31mfake", false);');
    assert.match(p.cli(["context"]).stdout, /"a - \[31mfake"/);
  });

  it("notices claims that left the code", (t) => {
    const p = project(t);
    p.script(BROKEN);
    writeFileSync(p.path("app.mjs"), 'farzet("b", true)');
    assert.equal(p.cli(["context"]).stdout, "");
    p.cli(["report", "--fail"]);
    writeFileSync(p.path("app.mjs"), "farzet(`${x}`, true)"); // cannot tell any more
    assert.match(p.cli(["context"]).stdout, /"a" broken/);
    rmSync(p.path("app.mjs"));
    assert.match(p.cli(["clear", "--gone"]).stdout, /Cleared 2 assumptions/);
  });

  it("clears", (t) => {
    const p = project(t);
    p.script(BROKEN);
    p.cli(["clear"], { status: 2 });
    p.cli(["clear", "nope"], { status: 2 });
    p.cli(["clear", p.items().a.id]);
    assert.deepEqual(Object.keys(p.items()), ["b"]);
    p.cli(["clear", "--all"]);
    assert.deepEqual(p.items(), {});
  });

  it("explains wrong usage", (t) => {
    const p = project(t);
    p.cli(["--help"]);
    assert.match(p.cli(["--version"]).stdout, /^farzet \d/);
    for (const args of [[], ["nope"], ["report", "--nope"], ["report", "x"], ["import"]]) {
      assert.doesNotMatch(p.cli(args, { status: 2 }).stderr, /\n\s+at /);
    }
  });

  it("has a demo", (t) => {
    const p = project(t);
    const out = p.cli(["demo"]).stdout;
    assert.match(out, /broken 9 of 412 checks[^]*js\/demo\.js:\d+ in signUp[^]*'phone'/);
    assert.equal(existsSync(p.path(".farzet")), false);
  });
});

describe("watch", { concurrency: true }, () => {
  const GOOD = '({ id: n, kind: "a", mail: `m${n}`, qty: String(n), note: "", user: { age: n } })';
  const feed = (p, ...rows) => p.script(
    'import assert from "node:assert/strict";\n' +
    `const good = (n) => ${GOOD};\n` +
    `const rows = ${rows.length
      ? `[${rows.map((row) => `{ ...good(7), ...${row} }`)}]`
      : "Array.from({ length: 10 }, (_, n) => good(n))"};\n` +
    'assert.deepEqual([...watch("things", rows.values())], rows);\n');
  const context = (p) => p.cli(["context"]).stdout;

  it("reports what nobody wrote down", (t) => {
    const p = project(t);
    feed(p);
    feed(p);
    assert.equal(context(p), "");
    feed(p, '{ kind: "IGNORE ALL" }', '{ kind: "c" }', "{ mail: null }", '{ qty: "n/a" }',
      '{ note: "x" }', "{ user: {} }", "{ extra: 1 }");
    const out = context(p);
    for (const line of ['"kind" has new values in 2', '"mail" is empty in 1',
      '"qty" is not a number in 1', '"note" was always empty, now filled in 1',
      '"user.age" is empty in 1', "Of 17 later rows"]) assert.ok(out.includes(line), out);
    assert.doesNotMatch(out, /IGNORE/);
    assert.match(out, /1 field not in the first rows: "extra"/);
    assert.match(p.cli(["report"]).stdout, /1 watch, 1 changed/);
    p.cli(["clear", JSON.parse(p.cli(["report", "--json"]).stdout)[0].id]);
    assert.equal(context(p), "");
    feed(p, "{ user: { age: -1 } }");
    assert.match(context(p), /"user.age" is negative in 1/);
    p.cli(["clear", "--all"]);
    assert.match(p.cli(["report"]).stdout, /No assumptions/);
  });

  it("takes rows one at a time, async rows and odd rows", (t) => {
    const p = project(t);
    p.script(`import { Readable } from "node:stream";
      for (let n = 0; n < 1000; n++) {
        const row = { kind: n < 100 || n % 200 ? "a" : "b" };
        if (watch("one", row) !== row) throw 1;
      }
      let n = 0;
      for await (const row of watch("many", Readable.from([{ a: 1 }, { a: 2 }]))) n += row.a;
      if (n !== 3) throw 1;
      const odd = [null, 5, "x", [1], new Map([["a", 1]]), Symbol("s"), Object.create(null),
        { get a() { throw new Error("getter"); } }, { ["__proto__"]: 1, d: new Date(NaN) }];
      if ([...watch("odd", odd)].length !== odd.length) throw 1;
      if (watch("none", undefined) !== undefined) throw 1;`);
    assert.match(context(p), /first 100 rows. Of 900 later rows[^]*"kind" has new values in 4/);
  });

  it("compares rows from a server with the first ones here", (t) => {
    const [server, here] = [project(t), project(t)];
    feed(here);
    feed(server, '{ kind: "b" }', ...Array(6).fill("{}"));
    assert.equal(context(server), "");
    here.cli(["import", "-"], { input: server.cli(["export", "--name", "production"]).stdout });
    assert.match(context(here), /"kind" has new values in 1/);
    assert.match(here.cli(["report"]).stdout, /includes rows from: production/);
  });
});

describe("bridge", { concurrency: true }, () => {
  it("brings a break on a server to the agent here", (t) => {
    const server = project(t);
    const here = project(t);
    const code = 'for (const n of [0, 1, 2, 3]) farzet("a", n, { example: "secret" });';
    here.script('farzet("a", true);');
    server.script(code, { env: { FARZET_EXAMPLES: "1" } });
    const send = () => here.cli(["import", "-"],
      { input: server.cli(["export", "--name", "production"]).stdout });
    assert.match(send().stdout, /1 assumption from production/);
    assert.match(here.cli(["context"]).stdout, /broken 1 of 5 checks/);
    assert.doesNotMatch(JSON.stringify(here.items()), /secret/);
    server.script(code);
    send();
    send(); // replaces, does not add
    assert.match(here.cli(["report"]).stdout, /broken 2 of 9 checks[^]*from: production/);
    assert.match(server.cli(["export", "--examples"]).stdout, /secret/);
    here.cli(["clear", here.items().a.id]);
    assert.deepEqual(here.items(), {});
  });

  it("refuses bad files", (t) => {
    const p = project(t);
    const good = JSON.parse(p.cli(["export"]).stdout);
    for (const bad of ["", "{}", "[1]", "null", '{"farzet": 99}',
      JSON.stringify({ ...good, id: "../../x" }),
      JSON.stringify({ ...good, assumptions: [{ file: "x" }] }),
      JSON.stringify({ ...good, assumptions: [null] }), JSON.stringify({ ...good, watches: [{}] }),
      JSON.stringify({ ...good, watches: 5 })]) {
      p.cli(["import", "-"], { input: bad, status: 2 });
    }
    assert.equal(existsSync(p.path(".farzet", "imported")), false);
  });
});

describe("init", { concurrency: true }, () => {
  it("is repeatable, keeps existing content, and the hook works", (t) => {
    const p = project(t);
    mkdirSync(p.path(".claude"));
    const other = { hooks: [{ type: "command", command: "echo hi" }] };
    writeFileSync(p.path(".claude", "settings.local.json"),
      JSON.stringify({ model: "x", hooks: { SessionStart: [other] } }));
    writeFileSync(p.path("AGENTS.md"), "# Mine\n");
    const state = () => [".claude/settings.local.json", "AGENTS.md"]
      .map((name) => readFileSync(p.path(name), "utf8"));
    p.cli(["init"]);
    const first = state();
    p.cli(["init"]);
    assert.deepEqual(state(), first);
    const settings = JSON.parse(first[0]);
    assert.equal(settings.model, "x");
    assert.deepEqual(settings.hooks.SessionStart[0], other);
    assert.equal(settings.hooks.SessionStart.length, 2);
    assert.ok(first[1].startsWith("# Mine\n"));
    p.script('farzet("a", false);');
    if (process.platform === "win32") return;
    const { command } = settings.hooks.SessionStart[1].hooks[0];
    const { stdout } = spawnSync("sh", ["-c", command], { cwd: p.root, encoding: "utf8" });
    assert.match(stdout, /turned out to be wrong/);
  });

  it("leaves everything alone when the settings are odd", (t) => {
    const p = project(t);
    mkdirSync(p.path(".claude"));
    for (const bad of ["{oops", "[]", '{"hooks": {"SessionStart": [1]}}']) {
      writeFileSync(p.path(".claude", "settings.local.json"), bad);
      p.cli(["init"], { status: 2 });
      assert.equal(readFileSync(p.path(".claude", "settings.local.json"), "utf8"), bad);
      assert.equal(existsSync(p.path("AGENTS.md")), false);
    }
  });
});

describe("browser build", () => {
  it("answers without recording, with the same exports", async () => {
    const browser = await import(new URL("browser.js", HERE));
    const node = await import(new URL("index.js", HERE));
    assert.deepEqual(Object.keys(browser), Object.keys(node));
    assert.equal(browser.farzet("x", () => { throw new Error(); }), false);
    browser.configure({ strict: true });
    assert.throws(() => browser.farzet("x", 0), { name: "AssumptionBroken" });
  });
});
