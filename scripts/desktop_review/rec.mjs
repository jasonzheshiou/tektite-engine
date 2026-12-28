// rec.mjs — record the desktop-viewport review walkthrough exactly as the reviewer walked it:
// one fresh browser at 390x844 (deviceScaleFactor 2, recorded at 780x1688), real clicks,
// real run. Produces build/session.webm + build/timeline.json for cut.mjs.
//   NODE_PATH=~/tools/ae-rec/node_modules node rec.mjs
import { createRequire } from "node:module";
const require = createRequire(import.meta.url);
const { chromium } = require("playwright");
import { readFileSync, writeFileSync, mkdirSync, existsSync, readdirSync, statSync, rmSync } from "node:fs";
import path from "node:path";
import { execSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const APP = process.env.AE_APP_URL || "http://127.0.0.1:8734/";
const OUT = path.join(HERE, "build");
mkdirSync(path.join(OUT, "vo"), { recursive: true });
const spec = JSON.parse(readFileSync(path.join(HERE, "review.json"), "utf8"));

const durOf = (i, vo) => {
  const w = path.join(OUT, "vo", `drs${String(i + 1).padStart(2, "0")}.wav`);
  if (existsSync(w) && statSync(w).size > 1000)
    return Number(execSync(`ffprobe -v error -show_entries format=duration -of csv=p=0 "${w}"`).toString().trim()) * 1000;
  return vo.split(/\s+/).length * 340 + 400;
};
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
if (existsSync(path.join(OUT, "video"))) for (const f of readdirSync(path.join(OUT, "video"))) rmSync(path.join(OUT, "video", f));

const browser = await chromium.launch({ headless: true });
const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1,
  recordVideo: { dir: path.join(OUT, "video"), size: { width: 1440, height: 900 } } });
const page = await ctx.newPage();
let pendingFile = null;
page.on("filechooser", (fc) => { if (pendingFile) { const f = pendingFile; pendingFile = null; fc.setFiles(f).catch(() => {}); } else fc.setFiles([]).catch(() => {}); });
await page.goto(APP, { waitUntil: "networkidle" });
await page.evaluate(() => { localStorage.clear(); sessionStorage.clear(); });
await page.goto(APP, { waitUntil: "networkidle" });
await sleep(1500);

const t0 = Date.now(); const now = () => Date.now() - t0;
const timeline = [];
let lastPos = { x: 720, y: 450 };
async function humanClick(sel) {
  const el = page.locator(sel).first();
  await el.waitFor({ state: "visible", timeout: 60000 });
  const box = await el.boundingBox();
  if (box) {
    const x = box.x + box.width / 2, y = box.y + box.height / 2;
    for (let k = 1; k <= 12; k++) { await page.mouse.move(lastPos.x + (x - lastPos.x) * k / 12, lastPos.y + (y - lastPos.y) * k / 12); await sleep(20); }
    lastPos = { x, y };
    await sleep(120);
  }
  await el.click();
}
const find = async (a) => {
  if (a.do === "clickSel") return humanClick(a.sel);
  if (a.do === "setFiles") {
    for (let t = 0; t < 3; t++) {
      try {
        const el = page.locator(a.sel).first();
        await el.waitFor({ state: "attached", timeout: 8000 });
        await el.setInputFiles(a.file);
        await sleep(a.wait || 1400);
        if (!a.verify || !(await page.getByText(a.verify).first().waitFor({ timeout: 6000 }).catch(() => "miss")).catch) return;
        if (!a.verify) return;
      } catch (e) { await sleep(1200); }
    }
    const el = page.locator(a.sel).first(); await el.setInputFiles(a.file); await sleep(a.wait || 1400);
    return;
  }
  if (a.do === "type") return page.locator(a.sel).first().fill(a.text);
  if (a.do === "press") return page.keyboard.press(a.key);
  if (a.do === "scroll") return page.mouse.move(720, 450).then(() => page.mouse.wheel(0, a.dy || 400)).then(() => sleep(a.ms || 700));
  if (a.do === "wait") return sleep(a.ms || 800);
  if (a.do === "gotoUrl") return page.goto(a.url, { waitUntil: "domcontentloaded" }).then(() => sleep(a.ms || 600));
  if (a.do === "expect") return page.getByText(new RegExp(a.text, a.flags || "")).first().waitFor({ timeout: a.timeout || 30000 });
  throw new Error("unknown action " + a.do);
};

for (let i = 0; i < spec.steps.length; i++) {
  const st = spec.steps[i];
  try { for (const a of st.act) await find(a); }
  catch (e) { console.error(`!! step ${i + 1} failed: ${String(e).split("\n")[0]}`); }
  const actEnd = now();
  const dur = durOf(i, st.vo);
  timeline.push({ tab: spec.id, title: spec.title, step: i + 1, vo: st.vo, actEndMs: actEnd, durMs: dur });
  const remain = dur - (now() - actEnd) - 300;
  if (remain > 0) await sleep(remain);
  console.log(`· step ${i + 1} @${actEnd}ms (${Math.round(dur)}ms vo)`);
}
await sleep(1200);
const webmDir = path.join(OUT, "video");
await browser.close();
const file = readdirSync(webmDir).find((f) => f.endsWith(".webm"));
writeFileSync(path.join(OUT, "timeline.json"), JSON.stringify({ webm: path.join(webmDir, file), endMs: now(), timeline }, null, 1));
console.log("session recorded:", file, Math.round(now() / 1000) + "s");
