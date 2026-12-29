// Used in browsers and edge runtimes, which have no disk to record on.
// Checks still return their answer; nothing is counted.
import { AssumptionBroken, evaluate } from "./evaluate.js";

let strict = false;

export function farzet(claim, holds) {
  const { ok, error } = evaluate(holds);
  if (!ok && strict) throw new AssumptionBroken(String(claim), { cause: error });
  return ok;
}

export function watch(name, rows) {
  return rows;
}

export function flush() {
  return true;
}

export function configure(settings) {
  strict = settings.strict ?? strict;
}

export { farzet as assume, AssumptionBroken };
