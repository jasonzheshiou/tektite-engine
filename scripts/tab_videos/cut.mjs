// cut.mjs — slice the one recorded session into one MP4 per tab: real navigation video,
// the tab's VO segments placed on their measured times, loudness to -16 LUFS, captions burned
// from the same cues (house style: Arial 30 bold, navy chip), plus an .srt sidecar per tab.
//   node cut.mjs [tabId ...]
import { readFileSync, writeFileSync, mkdirSync } from "node:fs";
import path from "node:path";
import { execSync, spawnSync } from "node:child_process";

import { fileURLToPath } from "node:url";
const HERE = path.dirname(fileURLToPath(import.meta.url));
const BUILD = path.join(HERE, "build");
const OUTDIR = path.resolve(HERE, "../../docs/ae_app_guide/tabs");
mkdirSync(OUTDIR, { recursive: true });
// sidecars live in a captions/ subfolder: every mp4 here carries burned-in captions,
// and a same-stem .srt/.vtt lying BESIDE the file makes players load a second set of
// subtitles on top of the burned ones. A folder over cannot be auto-loaded.
const SIDEDIR = path.join(OUTDIR, "captions");
mkdirSync(SIDEDIR, { recursive: true });
const { webm, timeline } = JSON.parse(readFileSync(path.join(BUILD, "timeline.json"), "utf8"));
// VP8 webm has sparse keyframes and no usable index: input-seek into it lands on the wrong
// scene. Transcode once to h264 (dense GOP, indexed), then fast input seeks are frame-accurate.
import { existsSync, statSync } from "node:fs";
const keyed = path.join(BUILD, "session-keyed.mp4");
if (!existsSync(keyed) || statSync(keyed).mtimeMs < statSync(webm).mtimeMs) {
  console.log("pre-transcoding webm → keyed mp4");
  const p = spawnSync("ffmpeg", ["-y", "-v", "error", "-i", webm, "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", keyed], { stdio: "inherit" });
  if (p.status !== 0) throw new Error("pre-transcode failed");
}
const tms = (s) => { const h = Math.floor(s / 3600), m = Math.floor(s / 60) % 60, sec = s % 60, ms = Math.round((s - Math.floor(s)) * 1000);
  return `${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}:${String(Math.floor(sec)).padStart(2, "0")},${String(ms).padStart(3, "0")}`; };
const tsv = (s) => tms(s).replace(",", ".");
// ASS wants H:MM:SS.cc (centiseconds) — three fields, always.
const att = (s) => { const h = Math.floor(s / 3600), m = Math.floor(s / 60) % 60, sec = Math.floor(s % 60), cs = Math.round((s - Math.floor(s)) * 100);
  return `${h}:${String(m).padStart(2, "0")}:${String(sec).padStart(2, "0")}.${String(Math.min(cs, 99)).padStart(2, "0")}`; };

const only = process.argv.slice(2);
const ids = [...new Set(timeline.map((e) => e.tab))].filter((id) => !only.length || only.includes(id));
for (const id of ids) {
  const rows = timeline.filter((e) => e.tab === id);
  const all = timeline;
  const i0 = all.indexOf(rows[0]);
  const prev = all[i0 - 1];
  const startMs = prev ? prev.actEndMs + prev.durMs + 300 : 0;
  const last = rows[rows.length - 1];
  const endMs = last.actEndMs + last.durMs + 900;
  const secs = (ms) => (ms - startMs) / 1000;
  const inRange = rows.filter((r) => r.actEndMs >= startMs);
  // audio: silence base + delayed VO segments, one loudness pass like every other film here
  const parts = inRange.map((r, k) => `[${k + 1}:a]aformat=sample_fmts=fltp:channel_layouts=stereo,adelay=${Math.round(secs(r.actEndMs) * 1000)}|${Math.round(secs(r.actEndMs) * 1000)}[s${k}]`).join(";");
  const mix = `anullsrc=r=48000:cl=stereo:d=${(endMs - startMs) / 1000}[base];[base]${inRange.map((_, k) => `[s${k}]`).join("")}amix=inputs=${inRange.length + 1}:duration=longest:normalize=0,loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000[a]`;
  const srt = inRange.map((r, k) => `${k + 1}\n${tms(secs(r.actEndMs))} --> ${tms(secs(r.actEndMs) + r.durMs / 1000)}\n${r.vo}\n`).join("\n");
  const srtPath = path.join(SIDEDIR, `${id}-en.srt`);
  writeFileSync(srtPath, srt + "\n");
  // burn from an ASS script (not the SRT): libass scales SRT defaults from PlayRes 384 and has
  // no BorderStyle 4 — this carries the exact house chip: Arial 30 at 1080p, opaque navy box.
  const ass = `[Script Info]\nScriptType: v4.00+\nPlayResX: 1920\nPlayResY: 1080\nWrapStyle: 0\nScaledBorderAndShadow: yes\n\n`
    + `[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n`
    + `Style: Default,Arial,30,&H00FFFFFF,&H00FFFFFF,&H002F2314,&H002F2314,-1,0,0,0,100,100,0,0,3,8,0,2,60,60,26,1\n\n`
    + `[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n`
    + inRange.map((r) => `Dialogue: 0,${att(secs(r.actEndMs))},${att(secs(r.actEndMs) + r.durMs / 1000)},Default,,0,0,0,,${r.vo.replace(/\n/g, " ")}`).join("\n") + "\n";
  const assPath = path.join(BUILD, `${id}.ass`);
  writeFileSync(assPath, ass);
  const vtt = "WEBVTT\n\n" + inRange.map((r) => `${tsv(secs(r.actEndMs))} --> ${tsv(secs(r.actEndMs) + r.durMs / 1000)}\n${r.vo}`).join("\n\n") + "\n";
  writeFileSync(path.join(SIDEDIR, `${id}-en.vtt`), vtt);
  const out = path.join(OUTDIR, `${id}.mp4`);
  const args = ["-y", "-v", "error",
    "-ss", (startMs / 1000).toFixed(3), "-t", ((endMs - startMs) / 1000).toFixed(3), "-i", keyed,
    ...inRange.flatMap((r) => ["-i", path.join(BUILD, "vo", `${r.tab}s${String(r.step).padStart(2, "0")}.wav`)]),
    "-filter_complex", parts ? `${parts};${mix}` : "anullsrc=r=48000:cl=stereo[a]",
    "-map", "0:v", "-map", "[a]",
    "-vf", `subtitles=${assPath}`,
    "-c:v", "libx264", "-crf", "19", "-preset", "medium", "-pix_fmt", "yuv420p",
    "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", out];
  console.log("cut", id, (endMs - startMs) / 1000 + "s");
  const r = spawnSync("ffmpeg", args, { stdio: "inherit" });
  if (r.status !== 0) throw new Error("ffmpeg failed for " + id);
}
console.log("done");
