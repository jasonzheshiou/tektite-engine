// build.mjs — bundle src/main.jsx + styles.css + the exported snapshot into ONE
// self-contained HTML file (dist/index.html). Same single-file format as the
// Experience Investigation react_port: React is bundled in, the only external
// request is Google Fonts, so the artifact can be opened from a file, a private
// GitHub Pages site, or an iframe without a backend.
import { build } from "esbuild";
import { readFileSync, writeFileSync, mkdirSync, existsSync, readdirSync, rmSync } from "node:fs";
import { gzipSync } from "node:zlib";
import { fileURLToPath } from "node:url";
import { execSync } from "node:child_process";
import path from "node:path";

const here = path.dirname(fileURLToPath(import.meta.url));

// Every copy of this file that anyone opens says which commit it came from, so
// "is this the latest?" is answered on the page instead of by comparing URLs.
let stamp = "unknown build";
try {
  const sha = execSync("git rev-parse --short HEAD", { cwd: here }).toString().trim();
  const tree = execSync("git status --porcelain src sample", { cwd: here }).toString().trim();
  const when = new Date().toString().match(/\w+ \w+ \d+ \d+:\d+/)[0];
  stamp = `${sha}${tree ? "*" : ""} · built ${when}`;
} catch (e) { /* no git, no stamp — the page still builds */ }

const result = await build({
  entryPoints: [path.join(here, "src/main.jsx")],
  bundle: true,
  format: "iife",
  target: "es2020",
  minify: true,
  jsx: "automatic",
  loader: { ".js": "jsx" },
  // study code now lives in ../engine — bare imports (react) resolve against this folder's
  // node_modules even when the importing file sits outside react_port
  nodePaths: [path.join(here, "node_modules")],
  define: { "process.env.NODE_ENV": '"production"', __BUILD__: JSON.stringify(stamp) },
  write: false,
  logLevel: "warning",
});
const js = result.outputFiles[0].text;

const css = readFileSync(path.join(here, "src/styles.css"), "utf8");
// React Flow ships its stylesheet as a package file; this build inlines one HTML file, so it
// is read in here rather than imported (a JS css-import would emit a second output file that
// this build would drop, and the canvas would arrive unstyled).
const flowCssPath = path.join(here, "node_modules/@xyflow/react/dist/style.css");
const flowCss = existsSync(flowCssPath) ? readFileSync(flowCssPath, "utf8") : "";
if (!flowCss) console.warn("WARN @xyflow/react style.css not found — the engine map will be unstyled");

// The snapshot written by ../scripts/export_react_snapshot.py, gzipped so the
// single file stays small. Missing means the exporter has not been run yet, and a
// build with no numbers would look fine and say nothing — so it is a hard error.
const dataPath = path.join(here, "sample/bundle.json");
if (!existsSync(dataPath)) {
  console.error("sample/bundle.json is missing. Run:\n" +
    "  ../.venv/bin/python ../scripts/export_react_snapshot.py");
  process.exit(1);
}
const gz = gzipSync(readFileSync(dataPath), { level: 9 });
const dataB64 = gz.toString("base64");
console.log(`sample/bundle.json: ${(gz.length / 1024).toFixed(0)} KiB gzipped`);

const template = readFileSync(path.join(here, "template.html"), "utf8");
// Function replacers, not strings: a minified bundle can contain "$&" or "$'"
// (esbuild happily names a variable "$"), and a string replacement would expand
// those as the matched placeholder, shredding the JS from the inside.
const html = template
  .replaceAll("/*__CSS__*/", () => css + "\n" + flowCss)
  .replaceAll("__DATA_B64__", () => dataB64)
  .replace("/*__JS__*/", () => js);

mkdirSync(path.join(here, "dist"), { recursive: true });
const out = path.join(here, "dist/index.html");
writeFileSync(out, html);
console.log(`wrote ${out} (${(html.length / 1024).toFixed(0)} KiB)`);

// The figure-parity sheet ships beside the app, so the tailnet route that already
// serves dist serves the sheet at /parity/index.html. The pages are generated from
// the markdown in docs/figure_parity by scripts/md_page.py, which this build runs
// first so a hosted page can never be older than its markdown.
const py = path.join(here, "..", ".venv", "bin", "python");
if (existsSync(py)) {
  execSync(`${JSON.stringify(py)} ${JSON.stringify(path.join(here, "..", "scripts", "md_page.py"))}`, { stdio: "inherit" });
}
const figs = path.join(here, "..", "docs", "figure_parity");
if (existsSync(figs)) {
  const dest = path.join(here, "dist", "parity");
  rmSync(dest, { recursive: true, force: true });
  mkdirSync(dest, { recursive: true });
  let bytes = 0;
  let files = 0;
  for (const f of readdirSync(figs)) {
    if (!/\.(html|png|jpg|jpeg|svg)$/i.test(f)) continue;
    const buf = readFileSync(path.join(figs, f));
    writeFileSync(path.join(dest, f), buf);
    bytes += buf.length;
    files += 1;
  }
  console.log(`dist/parity: ${files} files, ${(bytes / 1048576).toFixed(1)} MB · served at /parity/index.html`);
}
