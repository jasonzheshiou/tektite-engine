// cut.mjs — one phone-shaped film (780x1688): the recorded review, its VO placed on measured
// times, house navy-chip captions burned in, -16 LUFS. Sidecars go under captions/, never beside
// the mp4 (the captions are burned in). Output: docs/testing/2026-12-28/phone-review/.
import { readFileSync, writeFileSync, mkdirSync, existsSync, statSync } from "node:fs";
import path from "node:path";
import { execSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const BUILD = path.join(HERE, "build");
const OUTDIR = path.resolve(HERE, "../../docs/testing/2026-12-28/phone-review");
const CAPDIR = path.join(OUTDIR, "captions");
mkdirSync(OUTDIR, { recursive: true }); mkdirSync(CAPDIR, { recursive: true });
const { webm, timeline } = JSON.parse(readFileSync(path.join(BUILD, "timeline.json"), "utf8"));
const rows = timeline;

const ts = (s) => { const h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60); return `${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}:${(s % 60).toFixed(3).padStart(6, "0")}`; };
const tms = (s) => ts(s).replace(".", ",");
const att = (s) => { const h = Math.floor(s / 3600), m = Math.floor(s / 60) % 60, sec = Math.floor(s % 60), cs = Math.round((s - Math.floor(s)) * 100);
  return `${h}:${String(m).padStart(2, "0")}:${String(sec).padStart(2, "0")}.${String(cs).padStart(2, "0")}`; };

const endMs = Math.max(...rows.map((r) => r.actEndMs + r.durMs)) + 1200;
const secs = (ms) => ms / 1000;

// keyed h264 pass first (webm VP8 seeks badly), same trick as the tab harness
const keyed = path.join(BUILD, "keyed.mp4");
if (!existsSync(keyed) || statSync(keyed).mtimeMs < statSync(webm).mtimeMs) {
  console.log("pre-transcoding webm → keyed mp4");
  execSync(`ffmpeg -y -v error -i "${webm}" -c:v libx264 -preset veryfast -crf 18 -g 30 -pix_fmt yuv420p "${keyed}"`);
}

const parts = rows.map((r, k) => `[${k + 1}:a]aformat=sample_fmts=fltp:channel_layouts=stereo,adelay=${Math.round(secs(r.actEndMs) * 1000)}|${Math.round(secs(r.actEndMs) * 1000)}[s${k}]`).join(";");
const mix = `anullsrc=r=48000:cl=stereo:d=${secs(endMs)}[base];[base]${rows.map((_, k) => `[s${k}]`).join("")}amix=inputs=${rows.length + 1}:duration=longest:normalize=0,loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000[a]`;
const filt = `${mix};[0:v]scale=780:1688:force_original_aspect_ratio=decrease,pad=780:1688:(ow-iw)/2:(oh-ih)/2:color=0x101f2e[v]`;

const ass = `[Script Info]\nScriptType: v4.00+\nPlayResX: 780\nPlayResY: 1688\nWrapStyle: 0\nScaledBorderAndShadow: yes\n\n`
  + `[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n`
  + `Style: Default,Arial,40,&H00FFFFFF,&H00FFFFFF,&H002F2314,&H002F2314,-1,0,0,0,100,100,0,0,3,10,0,2,40,40,38,1\n\n`
  + `[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n`
  + rows.map((r) => `Dialogue: 0,${att(secs(r.actEndMs))},${att(secs(r.actEndMs) + r.durMs / 1000)},Default,,0,0,0,,${r.vo.replace(/\n/g, " ")}`).join("\n") + "\n";
const assPath = path.join(BUILD, "pr.ass");
writeFileSync(assPath, ass);

const NAME = process.env.NAME || "phone-review";
const out = path.join(OUTDIR, NAME + ".mp4");
// argv array (no shell); run from BUILD so the subtitles filter path has no spaces or colons
const { spawnSync } = await import("node:child_process");
const vchain = `[0:v]crop=390:844:0:0,scale=780:1688:flags=lanczos,pad=780:1688:color=0x101f2e,subtitles=pr.ass[v]`;
const args = ["-y", "-v", "error", "-i", keyed,
  ...rows.flatMap((r, k) => ["-i", path.join(BUILD, "vo", "prs" + String(k + 1).padStart(2, "0") + ".wav")]),
  "-filter_complex", `${parts};${mix};${vchain}`,
  "-map", "[v]", "-map", "[a]",
  "-c:v", "libx264", "-crf", "19", "-preset", "medium", "-pix_fmt", "yuv420p", "-r", "30",
  "-c:a", "aac", "-b:a", 160 + "k", "-movflags", "+faststart", "-t", secs(endMs).toFixed(3), out];
const rr = spawnSync("ffmpeg", args, { cwd: BUILD, stdio: "inherit" });
if (rr.status !== 0) process.exit(1);

const srt = rows.map((r, k) => `${k + 1}\n${tms(secs(r.actEndMs))} --> ${tms(secs(r.actEndMs) + r.durMs / 1000)}\n${r.vo}\n`).join("\n");
writeFileSync(path.join(CAPDIR, NAME + "-en.srt"), srt + "\n");
writeFileSync(path.join(CAPDIR, NAME + "-en.vtt"), "WEBVTT\n\n" + rows.map((r) => `${ts(secs(r.actEndMs))} --> ${ts(secs(r.actEndMs) + r.durMs / 1000)}\n${r.vo}`).join("\n\n") + "\n");
console.log("film:", out, execSync(`ffprobe -v error -show_entries format=duration -of csv=p=0 "${out}"`).toString().trim() + "s");
