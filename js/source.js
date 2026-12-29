// Is a recorded claim still in the code? src/farzet/_source.py does the same.
import { existsSync, readFileSync } from "node:fs";
import { isAbsolute, resolve } from "node:path";

import { clean } from "./text.js";

const CALL = /\b(farzet|assume|watch)\s*\(\s*(?:(['"`])((?:(?!\2)[^\\\n])*)\2\s*[,)])?/g;
const ALIAS = /\b(farzet|assume|watch)\s+as\b/g;

/** Returns a function that is true only when we are sure the claim was removed. */
export function goneChecker(root) {
  const cache = new Map();
  return ({ file, claim, baseline }) => {
    const watching = baseline !== undefined;
    const key = `${watching}\0${file}`;
    if (!cache.has(key)) cache.set(key, claimsIn(root, file, watching));
    const claims = cache.get(key);
    return claims !== null && !claims.has(claim);
  };
}

function claimsIn(root, file, watching) {
  if (file.includes("://") || file.startsWith("<")) return null;
  const path = resolve(root, file);
  if (!existsSync(path)) return isAbsolute(file) ? null : new Set();
  if (!/\.[mc]?[jt]sx?$/.test(file)) return null;
  const text = readFileSync(path, "utf8");
  const ours = ([, name]) => (name === "watch") === watching;
  if ([...text.matchAll(ALIAS)].some(ours)) return null;
  const claims = new Set();
  for (const [, , quote, claim] of [...text.matchAll(CALL)].filter(ours)) {
    if (!quote || (quote === "`" && claim.includes("${"))) return null;
    claims.add(clean(claim));
  }
  return claims;
}
