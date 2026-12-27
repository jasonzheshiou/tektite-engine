// rec.mjs — record the shipped app like a human: one fresh browser session, storage cleared,
// clicking the real navigation in tab order. Produces build/session.webm + build/timeline.json
// (every step's measured act end and its VO segment), consumed by cut.mjs.
//
//   NODE_PATH=~/tools/ae-rec/node_modules node rec.mjs [tabId ...]
//
// Steps come from tabs/*.json (sorted). Each step: act[] then hold for the VO's duration.
// VO durations are read from build/vo/*.wav (made by tts.mjs); a missing wav falls back to
// word-count * 340 ms so timelines still form before the voice exists.
import { createRequire } from "node:module";
const require = createRequire(import.meta.url); // NODE_PATH-resident playwright (ESM ignores NODE_PATH)
const { chromium } = require("playwright");
import { readFileSync, writeFileSync, mkdirSync, existsSync, readdirSync, statSync } from "node:fs";
import path from "node:path";
import { execSync } from "node:child_process";

import { fileURLToPath } from "node:url";
const HERE = path.dirname(fileURLToPath(import.meta.url));
const APP = process.env.AE_APP_URL || "http://127.0.0.1:8734/";
const OUT = path.join(HERE, "build");
mkdirSync(path.join(OUT, "vo"), { recursive: true });

const only = process.argv.slice(2);
const specs = readdirSync(path.join(HERE, "tabs")).filter((f) => f.endsWith(".json")).sort()
  .map((f) => JSON.parse(readFileSync(path.join(HERE, "tabs", f), "utf8")))
  .filter((s) => !only.length || only.includes(s.id));

const durOf = (id, i, vo) => {
  const w = path.join(OUT, "vo", `${id}s${String(i + 1).padStart(2, "0")}.wav`);
  if (existsSync(w) && statSync(w).size > 1000) {
    return Number(execSync(`ffprobe -v error -show_entries format=duration -of csv=p=0 "${w}"`).toString().trim()) * 1000;
  }
  return vo.split(/\s+/).length * 340 + 400;
};

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
for (const f of existsSync(path.join(OUT, "video")) ? readdirSync(path.join(OUT, "video")) : []) {
  const { rmSync } = await import("node:fs"); rmSync(path.join(OUT, "video", f));
}
const browser = await chromium.launch({ headless: true });
const page = await (await browser.newContext({ viewport: { width: 1920, height: 1080 },
  recordVideo: { dir: path.join(OUT, "video"), size: { width: 1920, height: 1080 } } })).newPage();
// a scripted click on "load your own file" must visibly open the picker and cancel itself (C-019)
page.on("filechooser", (fc) => { fc.setFiles([]).catch(() => {}); });

// A completely new visitor: nothing staged, no run, no sign-offs, no notes.
await page.goto(APP, { waitUntil: "networkidle" });
await page.evaluate(() => { localStorage.clear(); sessionStorage.clear(); });
await page.goto(APP, { waitUntil: "networkidle" });
await sleep(1500);

const t0 = Date.now();
const timeline = [];
const now = () => Date.now() - t0;

let lastPos = { x: 960, y: 540 };
async function humanClick(what, kind) {
  let h;
  if (kind === "button") {
    h = page.getByRole("button", { name: what });
    if (!(await h.count())) h = page.getByRole("link", { name: what }); // door entries are links
  } else h = page.locator(what);
  const el = h.first();
  await el.waitFor({ state: "visible", timeout: 60000 });
  const box = await el.boundingBox();
  if (box) { // glide like a hand, not a teleport
    const x = box.x + box.width / 2, y = box.y + box.height / 2;
    for (let k = 1; k <= 12; k++) { await page.mouse.move(lastPos.x + (x - lastPos.x) * k / 12, lastPos.y + (y - lastPos.y) * k / 12); await sleep(22); }
    lastPos = { x, y };
    await sleep(140);
  }
  await el.click();
}
const find = (a) => {
  if (a.do === "click") return humanClick(new RegExp(a.name, a.flags || "i"), "button");
  if (a.do === "clickSel") return humanClick(a.sel, "sel");
  if (a.do === "type") return page.locator(a.sel).first().fill(a.text);
  if (a.do === "press") return page.keyboard.press(a.key);
  if (a.do === "scroll") return page.mouse.move(960, 540).then(() => page.mouse.wheel(0, a.dy || 400)).then(() => sleep(a.ms || 700));
  if (a.do === "wait") return sleep(a.ms || 800);
  if (a.do === "gotoUrl") return page.goto(a.url, { waitUntil: "networkidle" }).then(() => sleep(a.ms || 600));
  if (a.do === "next") return page.evaluate(() => window.__next()).then(() => sleep(a.ms || 140));
  if (a.do === "expect") return page.getByText(new RegExp(a.text, a.flags || "")).first().waitFor({ timeout: a.timeout || 30000 });
  if (a.do === "goto") return page.goto(APP, { waitUntil: "networkidle" });
  throw new Error("unknown action " + a.do);
};

for (const spec of specs) {
  for (let i = 0; i < spec.steps.length; i++) {
    const st = spec.steps[i];
    try {
      for (const a of st.act) await find(a);
    } catch (e) {
      console.error(`!! ${spec.id} step ${i + 1} action failed: ${String(e).split("\n")[0]}`);
    }
    const actEnd = now();
    const dur = durOf(spec.id, i, st.vo);
    timeline.push({ tab: spec.id, title: spec.title, step: i + 1, vo: st.vo, actEndMs: actEnd, durMs: dur });
    const remain = dur - (now() - actEnd) - 350;
    if (remain > 0) await sleep(remain);
    console.log(`· ${spec.id} step ${i + 1} @${actEnd}ms (${Math.round(dur)}ms vo)`);
  }
}
await sleep(1200);
const webm = path.join(OUT, "video");
await browser.close();
const file = readdirSync(webm).find((f) => f.endsWith(".webm"));
writeFileSync(path.join(OUT, "timeline.json"), JSON.stringify({ webm: path.join(webm, file), endMs: now(), timeline }, null, 1));
console.log("session recorded:", path.join(webm, file), Math.round(now() / 1000) + "s");
