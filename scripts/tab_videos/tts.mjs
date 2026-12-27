// tts.mjs — one voice line per step, the study's established r10-e3 voice (nucbox-ops sound
// say, one-shot per invocation), rsynced to build/vo/. Idempotent: existing wavs are skipped.
//   node tts.mjs [tabId ...]
import { readFileSync, existsSync, mkdirSync, readdirSync, statSync } from "node:fs";
import path from "node:path";
import { execSync } from "node:child_process";

import { fileURLToPath } from "node:url";
const HERE = path.dirname(fileURLToPath(import.meta.url));
const OUT = path.join(HERE, "build", "vo");
mkdirSync(OUT, { recursive: true });
const only = process.argv.slice(2);
const specs = readdirSync(path.join(HERE, "tabs")).filter((f) => f.endsWith(".json")).sort()
  .map((f) => JSON.parse(readFileSync(path.join(HERE, "tabs", f), "utf8")))
  .filter((s) => !only.length || only.includes(s.id));

for (const spec of specs) {
  for (let i = 0; i < spec.steps.length; i++) {
    const name = `${spec.id}s${String(i + 1).padStart(2, "0")}`;
    const w = path.join(OUT, name + ".wav");
    if (existsSync(w) && statSync(w).size > 1000) { console.log("have", name); continue; }
    const text = spec.steps[i].vo.replace(/"/g, "").replace(/'/g, "'\\''"); // safe inside the ssh single-quote
    console.log("say", name);
    let tries = 0;
    for (;;) {
      try {
        execSync(`ssh -o ConnectTimeout=10 nucbox-ops 'cd ~/Sound_Sandbox && ./bin/sound say "${text}" --ref voice-ref/r10-e3.wav --language english --name ${name}'`, { stdio: "inherit" });
        execSync(`rsync -q "nucbox-ops:~/Sound_Sandbox/out/${name}.wav" "${OUT}/"`, { stdio: "inherit" });
        if (!existsSync(w)) throw new Error("wav did not arrive");
        break;
      } catch (e) {
        if (++tries >= 3) throw e;
        console.log("  retry after: " + String(e).split("\n")[0]);
        execSync("sleep 8");
      }
    }
  }
}
let missing = 0;
for (const spec of specs) for (let i = 0; i < spec.steps.length; i++) {
  const w = path.join(OUT, `${spec.id}s${String(i + 1).padStart(2, "0")}.wav`);
  if (!existsSync(w) || statSync(w).size < 1000) { missing++; console.error("MISSING " + w); }
}
if (missing) { console.error(missing + " lines missing"); process.exit(1); }
console.log("voice ready — every line present");
