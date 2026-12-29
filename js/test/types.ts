// Checked with `tsc --noEmit`, never run.
import { assume, AssumptionBroken, configure, farzet, flush } from "farzet";

const user: { email: string | null } = { email: null };
const ok: boolean = farzet("a", user.email != null, { because: "b", example: 1 });
assume("a", () => user.email!.length > 0);
assume("a", user.email);
configure({ strict: ok });
flush();
new AssumptionBroken("x");
// @ts-expect-error a promise is always truthy
farzet("a", Promise.resolve(true));
// @ts-expect-error an async check would never be awaited
farzet("a", async () => true);
// @ts-expect-error the claim is a string
farzet(1, true);
