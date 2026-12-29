// Run by `farzet demo`: a guess that passes its test and breaks on real data.
import { fileURLToPath } from "node:url";

import { configure, farzet } from "./index.js";

configure({ root: fileURLToPath(new URL("..", import.meta.url)), examples: true });

function signUp(user) {
  const reachable = farzet("every user has an email", user.email !== null, {
    because: "the signup form requires it",
    example: user.via,
  });
  if (!reachable) return "skipped";
  farzet("names are never empty", user.name !== "");
  return "welcome mail sent";
}

console.log("An agent wrote signUp() and guessed that every user has an email.");
console.log("Its test passes:", signUp({ name: "Ada", email: "ada@example.com", via: "form" }));
console.log("Now 411 real users arrive, and some of them signed up by phone...\n");
for (let n = 0; n < 411; n++) {
  const byPhone = n % 47 === 5;
  signUp({
    name: `user${n}`,
    email: byPhone ? null : `user${n}@example.com`,
    via: byPhone ? "phone" : "form",
  });
}
