// Local-only static server. The two cross-origin headers are what let
// emulators use shared memory (and therefore threads).
import { createReadStream, realpathSync, statSync } from "node:fs";
import { createServer } from "node:http";
import { dirname, extname, join, sep } from "node:path";
import { fileURLToPath } from "node:url";

const root = realpathSync(dirname(fileURLToPath(import.meta.url)));
const port = Number(process.env.PORT || 8095);
const types = {
  ".html": "text/html; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".mjs": "text/javascript; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".webmanifest": "application/manifest+json",
  ".wasm": "application/wasm",
  ".png": "image/png",
  ".svg": "image/svg+xml"
};

// /apps/* comes from the apps folder, everything else from public.
function resolve(pathname) {
  if (pathname.split("/").some((part) => part.startsWith("."))) return null;
  const base = join(root, pathname.startsWith("/apps/") ? "apps" : "public");
  const rest = pathname.startsWith("/apps/") ? pathname.slice(5) : pathname;
  try {
    let file = realpathSync(join(base, rest));
    if (statSync(file).isDirectory()) file = realpathSync(join(file, "index.html"));
    return file.startsWith(base + sep) && statSync(file).isFile() ? file : null;
  } catch {
    return null;
  }
}

createServer((request, response) => {
  let pathname;
  try {
    pathname = decodeURIComponent(new URL(request.url, "http://localhost").pathname);
  } catch {
    pathname = "/.invalid";
  }
  const file = resolve(pathname);
  if (!file) {
    response.writeHead(404, { "content-type": "text/plain" }).end("Not found");
    return;
  }
  response.writeHead(200, {
    "content-type": types[extname(file)] ?? "application/octet-stream",
    "cache-control": "no-store",
    "cross-origin-opener-policy": "same-origin",
    "cross-origin-embedder-policy": "require-corp"
  });
  createReadStream(file).pipe(response);
}).listen(port, "127.0.0.1", () => {
  console.log(`Dan's A-Shapps launcher: http://127.0.0.1:${port}/`);
});
