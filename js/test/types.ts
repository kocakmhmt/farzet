// Checked with `tsc --noEmit`, never run.
import { assume, AssumptionBroken, configure, farzet, flush, watch } from "@kocakmhmt/farzet";

const user: { email: string | null } = { email: null };
const ok: boolean = farzet("a", user.email != null, { because: "b", example: 1 });
assume("a", () => user.email!.length > 0);
assume("a", user.email);
configure({ strict: ok });
for (const row of watch("rows", [{ a: 1 }])) row.a.toFixed();
const one: number = watch("rows", { a: 1 }).a;
async function read(rows: AsyncIterable<{ a: number }>) {
  for await (const row of watch("rows", rows)) row.a.toFixed(one);
}
void read;
flush();
new AssumptionBroken("x");
// @ts-expect-error a promise is always truthy
farzet("a", Promise.resolve(true));
// @ts-expect-error an async check would never be awaited
farzet("a", async () => true);
// @ts-expect-error the claim is a string
farzet(1, true);
