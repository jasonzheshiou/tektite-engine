// serve.mjs — plain static server for dist/, so the built single file can be
// checked in a browser (and behind `tailscale serve`) without any build tooling.
//    node scripts/serve.mjs [port]     default 8733
import { createServer } from "node:http";
import { readFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import path from "node:path";

const ROOT = path.join(path.dirname(fileURLToPath(import.meta.url)), "..", "dist");
const PORT = parseInt(process.argv[2] || "8733", 10);
const MIME = { ".html": "text/html; charset=utf-8", ".js": "text/javascript",
               ".css": "text/css", ".json": "application/json",
               ".png": "image/png", ".svg": "image/svg+xml" };

createServer(async (req, res) => {
  const url = new URL(req.url, "http://localhost");
  let file = path.join(ROOT, decodeURIComponent(url.pathname));
  if (!file.startsWith(ROOT)) { res.writeHead(403).end("forbidden"); return; }
  if (url.pathname === "/" || !path.extname(file)) file = path.join(ROOT, "index.html");
  try {
    const body = await readFile(file);
    res.writeHead(200, { "content-type": MIME[path.extname(file)] || "application/octet-stream",
                         "cache-control": "no-store" });
    res.end(body);
  } catch {
    res.writeHead(404, { "content-type": "text/plain" }).end("not found");
  }
}).listen(PORT, "0.0.0.0", () => console.log(`dist/ on http://0.0.0.0:${PORT}/`));
