// Is a recorded claim still in the code? src/farzet/_source.py does the same.
import { existsSync, readFileSync } from "node:fs";
import { isAbsolute, resolve } from "node:path";

import { clean } from "./store.js";

const CALL = /\b(?:farzet|assume)\s*\(\s*(?:(['"`])((?:(?!\1)[^\\\n])*)\1\s*[,)])?/g;
const ALIAS = /\b(?:farzet|assume)\s+as\b/;

/** Returns a function that is true only when we are sure the claim was removed. */
export function goneChecker(root) {
  const cache = new Map();
  return ({ file, claim }) => {
    if (!cache.has(file)) cache.set(file, claimsIn(root, file));
    const claims = cache.get(file);
    return claims !== null && !claims.has(claim);
  };
}

function claimsIn(root, file) {
  if (file.includes("://") || file.startsWith("<")) return null;
  const path = resolve(root, file);
  if (!existsSync(path)) return isAbsolute(file) ? null : new Set();
  if (!/\.[mc]?[jt]sx?$/.test(file)) return null;
  const text = readFileSync(path, "utf8");
  if (ALIAS.test(text)) return null;
  const claims = new Set();
  for (const [, quote, claim] of text.matchAll(CALL)) {
    if (!quote || (quote === "`" && claim.includes("${"))) return null;
    claims.add(clean(claim));
  }
  return claims;
}
