/** A check that is already settled. A promise is always truthy, so it is refused. */
type Settled<T> = T extends PromiseLike<unknown>
  ? never
  : T extends () => PromiseLike<unknown>
    ? never
    : T;

export interface Options {
  /** Why you believed it. */
  because?: string;
  /** A value to keep when the claim breaks. Ignored unless enabled. */
  example?: unknown;
}

/**
 * Record whether an assumption holds right now, and return the answer.
 *
 * @param claim The assumption as a fixed sentence, e.g. "every user has an email".
 * @param holds The check. Pass an inline arrow function if evaluating it could throw.
 *
 * Never throws, unless strict mode is on.
 */
export function farzet<T>(claim: string, holds: T & Settled<T>, options?: Options): boolean;
export { farzet as assume };

/** Write counts to disk now. Returns false if that was not possible. */
export function flush(): boolean;

/** Override the environment settings from code. */
export function configure(settings: {
  root?: string;
  enabled?: boolean;
  strict?: boolean;
  examples?: boolean;
}): void;

/** Thrown for a broken assumption, in strict mode only. */
export class AssumptionBroken extends Error {}
