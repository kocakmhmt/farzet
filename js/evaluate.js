/** Thrown for a broken assumption, in strict mode only. */
export class AssumptionBroken extends Error {
  name = "AssumptionBroken";
}

/** Answer the check without ever throwing. */
export function evaluate(holds) {
  try {
    // Only an inline function is a check to run. A named one is a value, as in
    // farzet("handler is set", handler), and calling it would have side effects.
    const value = typeof holds === "function" && holds.name === "" ? holds() : holds;
    if (typeof value?.then === "function") {
      value.then(undefined, () => {}); // a rejection must not crash the host program
      return { ok: false, error: new TypeError("the check is a promise; await it first") };
    }
    return { ok: Boolean(value) };
  } catch (error) {
    return { ok: false, error: error ?? new Error("the check threw nothing") };
  }
}
