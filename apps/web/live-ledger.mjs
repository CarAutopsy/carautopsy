// DACH-012 single-command local launcher: Python live ledger API (loopback)
// + the existing Node web server (loopback). Usage: npm run live
// Options: --web-port <n> (default 3199), --api-port <n> (default 3212),
// --python <cmd> (default: $PYTHON, else python3 on POSIX / python on Windows).
import { spawn } from "node:child_process";
import { existsSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, "../..");
const args = process.argv.slice(2);
const opt = (name, fallback) => {
  const idx = args.indexOf(name);
  return idx >= 0 && args[idx + 1] ? args[idx + 1] : fallback;
};
const webPort = Number(opt("--web-port", process.env.PORT || "3199"));
const apiPort = Number(opt("--api-port", "3212"));
if (!Number.isInteger(webPort) || !Number.isInteger(apiPort)) {
  console.error("Invalid port");
  process.exit(2);
}
const python = opt("--python", process.env.PYTHON || (process.platform === "win32" ? "python" : "python3"));
const apiScript = path.join(ROOT, "apps/api/live_ledger_service.py");
if (!existsSync(apiScript)) {
  console.error("Live ledger API script not found; run from a DACH-012 checkout.");
  process.exit(2);
}

const children = [];
function stopAll(code = 0) {
  for (const child of children) {
    if (!child.killed) child.kill();
  }
  process.exit(code);
}
process.on("SIGINT", () => stopAll(0));
process.on("SIGTERM", () => stopAll(0));

const api = spawn(python, [apiScript, "--host", "127.0.0.1", "--port", String(apiPort)], {
  cwd: ROOT, stdio: "inherit",
});
children.push(api);
api.on("error", err => {
  console.error(`Failed to start Python API (${python}): ${err.message}`);
  stopAll(1);
});
api.on("exit", (code) => {
  if (code !== null && code !== 0) stopAll(code || 1);
});

async function waitForHealth() {
  const deadline = Date.now() + 60_000;
  while (Date.now() < deadline) {
    try {
      const res = await fetch(`http://127.0.0.1:${apiPort}/health`);
      if (res.ok) return true;
    } catch { /* not up yet */ }
    await new Promise(resolve => setTimeout(resolve, 500));
  }
  return false;
}

const healthy = await waitForHealth();
if (!healthy) {
  console.error(`Live ledger API did not become healthy on http://127.0.0.1:${apiPort}/health`);
  stopAll(1);
}
const env = { ...process.env, DACH012_API_URL: `http://127.0.0.1:${apiPort}` };
const web = spawn(process.execPath, ["ledger-preview.mjs", "--port", String(webPort)], {
  cwd: HERE, env, stdio: "inherit",
});
children.push(web);
web.on("error", err => { console.error(err.message); stopAll(1); });
web.on("exit", code => stopAll(code || 0));
console.log(`CarAutopsy live ledger: http://127.0.0.1:${webPort}/ledger`);
console.log(`Catalogue (existing):  http://127.0.0.1:${webPort}/`);
console.log("Press Ctrl-C to stop both services.");
