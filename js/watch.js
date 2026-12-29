// What the rows of a dataset look like, and how later rows differ.
// The reasoning is in src/farzet/_watch.py, which does the same and shares the files.
import { createHash } from "node:crypto";

import { clean } from "./text.js";

export const BASELINE_ROWS = 100;
const ENOUGH_ROWS = 5;
const MAX_FIELDS = 100;
const MAX_VALUES = 20;
const MAX_DEPTH = 3;
const GROUP_ABOVE = 2;

const NUMBER = /^[+-]?([0-9]+\.?[0-9]*|\.[0-9]+)([eE][+-]?[0-9]+)?$/;
const PLAIN_NAME = /^[A-Za-z_][A-Za-z0-9_.-]{0,39}$/;

export const emptyProfile = () => ({ rows: 0, wide: false, fields: new Map() });
const emptyField = () => ({ kinds: new Map(), negative: 0, values: new Map() });

const plus = (map, key, n) => map.set(key, (map.get(key) ?? 0) + n);
const filled = (field) => [...field.kinds.values()].reduce((sum, n) => sum + n, 0);

export function addRow(profile, row) {
  profile.rows += 1;
  for (const [name, value] of pairs(row, "", 1)) {
    const [kind, text] = kindOf(value);
    let field = profile.fields.get(name);
    if (!field) {
      if (profile.fields.size >= MAX_FIELDS) {
        profile.wide = true;
        continue;
      }
      profile.fields.set(name, (field = emptyField()));
    }
    if (!kind) continue;
    plus(field.kinds, kind, 1);
    if (kind === "number" && Number(text) < 0) field.negative += 1;
    if (field.values) {
      plus(field.values, text, 1);
      if (field.values.size > MAX_VALUES) field.values = null;
    }
  }
}

function isPlain(value) {
  if (value === null || typeof value !== "object") return false;
  const prototype = Object.getPrototypeOf(value);
  return prototype === null || prototype === Object.prototype;
}

function* pairs(row, prefix, depth) {
  let entries;
  if (Array.isArray(row)) entries = row.map((value, n) => [`column ${n + 1}`, value]);
  else if (row instanceof Map) entries = row;
  else if (row !== null && typeof row === "object") entries = Object.entries(row);
  else entries = [["value", row]];
  for (const [key, value] of entries) {
    if (isPlain(value) && depth < MAX_DEPTH && Object.keys(value).length > 0) {
      yield* pairs(value, `${prefix}${String(key)}.`, depth + 1);
    } else {
      yield [prefix + String(key), value];
    }
  }
}

/** What sort of value it is, and its text. The sort is "" for an empty one. */
function kindOf(value) {
  switch (typeof value) {
    case "string": {
      const text = value.trim();
      if (!text) return ["", ""];
      return [NUMBER.test(text) ? "number" : "text", text.slice(0, 200)];
    }
    case "boolean":
      return ["boolean", String(value)];
    case "bigint":
      return ["number", String(value)];
    case "number":
      return Number.isNaN(value) ? ["", ""] : ["number", String(value)];
    case "undefined":
      return ["", ""];
  }
  if (value === null) return ["", ""];
  if (value instanceof Date) return ["date", String(value.getTime())];
  if (Array.isArray(value)) return value.length ? ["list", "list"] : ["", ""];
  if (value instanceof Set || value instanceof Map) return value.size ? ["list", "list"] : ["", ""];
  if (isPlain(value) && Object.keys(value).length === 0) return ["", ""];
  return ["object", "object"];
}

/** The form that is stored: no values, only short hashes of them. */
export function hashed(profile) {
  const fields = new Map();
  for (const [name, field] of profile.fields) {
    let values = null;
    if (field.values) {
      values = new Map();
      for (const [text, n] of field.values) {
        plus(values, createHash("sha256").update(text).digest("hex").slice(0, 8), n);
      }
    }
    const key = clean(name);
    const added = { kinds: field.kinds, negative: field.negative, values };
    fields.set(key, fields.has(key) ? addFields(fields.get(key), added) : added);
  }
  return { rows: profile.rows, wide: profile.wide, fields };
}

function sum(a, b) {
  const total = new Map(a);
  for (const [key, n] of b) plus(total, key, n);
  return total;
}

function addFields(a, b) {
  const values = a.values && b.values ? sum(a.values, b.values) : null;
  return {
    kinds: sum(a.kinds, b.kinds),
    negative: a.negative + b.negative,
    values: values && values.size <= MAX_VALUES ? values : null,
  };
}

function addProfiles(a, b) {
  const fields = new Map(a.fields);
  let wide = a.wide || b.wide;
  for (const [name, field] of b.fields) {
    if (fields.has(name)) fields.set(name, addFields(fields.get(name), field));
    else if (fields.size < MAX_FIELDS) fields.set(name, field);
    else wide = true;
  }
  return { rows: a.rows + b.rows, wide, fields };
}

/** Add a later record. Its first rows only extend a baseline still being made. */
function mergeWatch(old, now) {
  const learning = old.baseline.rows < ENOUGH_ROWS || (old.run !== "" && old.run === now.run);
  return {
    ...now,
    run: learning ? now.run : old.run,
    first_seen: Math.min(old.first_seen, now.first_seen),
    last_seen: Math.max(old.last_seen, now.last_seen),
    baseline: learning ? addProfiles(old.baseline, now.baseline) : old.baseline,
    rest: addProfiles(learning ? old.rest : addProfiles(old.rest, now.baseline), now.rest),
    seen_in: [...new Set([...(old.seen_in ?? []), ...(now.seen_in ?? [])])],
  };
}

export function combineWatches(watches) {
  const found = new Map();
  for (const watch of watches) {
    const key = `${watch.file}\0${watch.claim}`;
    found.set(key, found.has(key) ? mergeWatch(found.get(key), watch) : watch);
  }
  return [...found.values()];
}

/** Everything seen so far is now expected. */
export function accepted(watch) {
  const baseline = addProfiles(watch.baseline, watch.rest);
  return { ...watch, run: "", baseline, rest: emptyProfile(), seen_in: [] };
}

export function watchId(watch) {
  return createHash("sha256").update(`${watch.file}\0${watch.claim}\0watch`)
    .digest("hex").slice(0, 8);
}

/** How later rows differ from the first ones. */
export function differences({ baseline, rest }) {
  if (baseline.rows < ENOUGH_ROWS || rest.rows === 0) return [];
  const found = Object.fromEntries(Object.keys(SORTS).map((sort) => [sort, []]));
  // Fields with text come first: they tell what a row is, numbers vary by nature.
  const isNumeric = ([, field]) => Number(!field.kinds.has("text"));
  for (const [name, before] of [...baseline.fields].sort((a, b) => isNumeric(a) - isNumeric(b))) {
    const now = rest.fields.get(name) ?? (rest.wide ? null : emptyField());
    if (!now) continue;
    for (const [sort, n] of compare(baseline, before, rest, now)) found[sort].push([name, n]);
  }
  if (!baseline.wide) {
    found.added = [...rest.fields]
      .filter(([name, field]) => field.kinds.size && !baseline.fields.has(name))
      .map(([name, field]) => [name, filled(field)]);
  }
  const single = [];
  const grouped = [];
  for (const [sort, [one, many]] of Object.entries(SORTS)) {
    const names = found[sort].map(([name]) => name);
    if (one && names.length <= GROUP_ABOVE) {
      single.push(...found[sort].map(([name, n]) => [n, `"${name}" ${one} ${n}`]));
    } else if (names.length) {
      grouped.push(`${countFields(names)} ${many}${suchAs(names)}`);
    }
  }
  return [...single.sort((a, b) => a[0] - b[0]).map(([, text]) => text), ...grouped];
}

// Each sort of difference: the text for one field, and for several.
const SORTS = {
  empty: ["is empty in", "empty in some"],
  "not a number": ["is not a number in", "not a number in some"],
  type: ["has another type in", "with another type in some"],
  negative: ["is negative in", "negative in some"],
  values: ["has new values in", "with new values in some"],
  added: ["", "not in the first rows"],
  varied: ["", "with few values before, many now"],
  filled: ["was always empty, now filled in", "always empty before, filled now"],
};

const countFields = ({ length }) => (length === 1 ? "1 field" : `${length} fields`);

function suchAs(names) {
  // Names that were not in the first rows may come from a stranger, so only plain ones.
  const plain = names.filter((name) => PLAIN_NAME.test(name)).slice(0, 3).map((n) => `"${n}"`);
  if (plain.length === 0) return "";
  return (plain.length === names.length ? ": " : ", such as ") + plain.join(", ");
}

function* compare(first, before, rest, now) {
  const seen = filled(now);
  if (before.kinds.size === 0) {
    if (seen) yield ["filled", seen];
    return;
  }
  const empty = rest.rows - seen;
  if (filled(before) === first.rows && empty > 0) yield ["empty", empty];
  let other = 0;
  for (const [kind, n] of now.kinds) if (!before.kinds.has(kind)) other += n;
  const only = before.kinds.size === 1 ? [...before.kinds.keys()][0] : "";
  if (only === "number" && other) {
    yield ["not a number", other];
    return;
  }
  if (only === "text") other -= now.kinds.get("number") ?? 0; // a name can look like a number
  if (other > 0) yield ["type", other];
  if (before.kinds.has("number") && !before.negative && now.negative) {
    yield ["negative", now.negative];
  }
  if (!before.values || filled(before) < ENOUGH_ROWS * before.values.size) return;
  if (before.kinds.has("number") && before.values.size > 1) return;
  if (!now.values) {
    yield ["varied", seen];
    return;
  }
  let fresh = 0;
  for (const [value, n] of now.values) if (!before.values.has(value)) fresh += n;
  if (fresh) yield ["values", fresh];
}

export function watchToJson({ seen_in, ...watch }) {
  const profile = ({ rows, wide, fields }) => ({
    rows, wide,
    fields: Object.fromEntries([...fields].map(([name, field]) => [name, {
      kinds: Object.fromEntries(field.kinds),
      negative: field.negative,
      values: field.values && Object.fromEntries(field.values),
    }])),
  });
  return { ...watch, baseline: profile(watch.baseline), rest: profile(watch.rest) };
}

/** Read stored watches, trusting nothing in them. */
export function parseWatches(rows) {
  if (rows == null) return [];
  if (!Array.isArray(rows)) throw bad();
  return rows.map((row) => ({
    file: string(row?.file), claim: string(row.claim),
    line: number(row.line), function: string(row.function), run: string(row.run),
    first_seen: number(row.first_seen), last_seen: number(row.last_seen),
    baseline: parseProfile(row.baseline), rest: parseProfile(row.rest),
  }));
}

const bad = () => new Error("not a complete farzet summary");

function string(value) {
  if (typeof value !== "string") throw bad();
  return clean(value);
}

function number(value) {
  if (!Number.isFinite(value)) throw bad();
  return value;
}

function entries(value) {
  if (!isPlain(value)) throw bad();
  return Object.entries(value);
}

const counts = (value) => new Map(entries(value).map(([key, n]) => [clean(key), number(n)]));

function parseProfile(row) {
  const fields = new Map();
  for (const [name, field] of entries(row?.fields).slice(0, MAX_FIELDS)) {
    fields.set(clean(name), {
      kinds: counts(field?.kinds),
      negative: number(field.negative),
      values: field.values === null ? null : counts(field.values),
    });
  }
  return { rows: number(row.rows), wide: Boolean(row.wide), fields };
}
