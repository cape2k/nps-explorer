// Syntax-checks the page's JavaScript without running it: app.js and every inline <script> in index.html.
//   node check-js.mjs
import { readFileSync } from "node:fs";
import { Script } from "node:vm";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = dirname(fileURLToPath(import.meta.url));
const html = readFileSync(join(root, "index.html"), "utf8");
const jobs = [["app.js", readFileSync(join(root, "app.js"), "utf8")]];
let n = 0;
for (const m of html.matchAll(/<script(?![^>]*\bsrc=)[^>]*>([\s\S]*?)<\/script>/g)) {
  jobs.push(["index.html inline script " + ++n, m[1]]);
}

let bad = 0;
for (const [name, src] of jobs) {
  try {
    new Script(src, { filename: name });
  } catch (e) {
    bad++;
    const lines = String(e.stack).split("\n").slice(0, 5).map((l) => (l.length > 200 ? l.slice(0, 200) + "..." : l));
    console.error("FAIL " + name + "\n" + lines.join("\n"));
  }
}
if (bad) process.exit(1);
console.log("OK: no syntax errors in " + jobs.length + " scripts (app.js and " + n + " inline in index.html)");
