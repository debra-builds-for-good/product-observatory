#!/usr/bin/env node
// One command to run Product Observatory locally: `npm start`
//
// First run: creates backend/.venv, installs Python packages, installs the
// frontend's npm packages, and generates the synthetic data. Then it starts the FastAPI backend (:8001) and the
// React dev server (:5174) and opens your browser. Ctrl+C stops both.
// (Ports differ from Signal Desk's 8000/5173, so both portfolio apps can run at once.)
// The database is migrated and, if empty, seeded on every start (safe to repeat).
//
//   npm start            set up if needed, run both, open browser
//   npm run setup        set up only
//   npm test             run backend and frontend tests
//   npm run db:reset     delete everything and regenerate the synthetic data
//   npm run benchmark    re-score both methods over 20 generated datasets
//   npm start -- --no-open   don't open a browser

import { spawn, spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import net from "node:net";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..");
const BACKEND = join(ROOT, "backend");
const FRONTEND = join(ROOT, "frontend");
const VENV = join(BACKEND, ".venv");
const WIN = process.platform === "win32";
const VENV_PY = WIN ? join(VENV, "Scripts", "python.exe") : join(VENV, "bin", "python");
const NPM = WIN ? "npm.cmd" : "npm";
const API_PORT = Number(process.env.API_PORT || 8001);
const UI_PORT = Number(process.env.UI_PORT || 5174);
const args = new Set(process.argv.slice(2));

const say = (m) => console.log(`\x1b[1m[observatory]\x1b[0m ${m}`);
const fail = (m) => { console.error(`\x1b[31m[observatory] ${m}\x1b[0m`); process.exit(1); };

function run(cmd, cmdArgs, opts = {}) {
  const r = spawnSync(cmd, cmdArgs, { stdio: "inherit", shell: WIN, ...opts });
  if (r.status !== 0) fail(`Command failed: ${cmd} ${cmdArgs.join(" ")}`);
}

// ---- Python -----------------------------------------------------------------
function findPython() {
  const candidates = WIN ? [["py", ["-3"]], ["python", []], ["python3", []]] : [["python3", []], ["python", []]];
  for (const [cmd, pre] of candidates) {
    const r = spawnSync(cmd, [...pre, "-c", "import sys;print('%d.%d' % sys.version_info[:2])"], { encoding: "utf8", shell: WIN });
    if (r.status === 0) {
      const [maj, min] = r.stdout.trim().split(".").map(Number);
      if (maj === 3 && min >= 10) return [cmd, pre];
    }
  }
  return null;
}

function setupBackend() {
  if (!existsSync(VENV_PY)) {
    const py = findPython();
    if (!py) fail("Python 3.10 or newer is needed. Install it from https://www.python.org/downloads/ and run npm start again.");
    say("Creating Python environment in backend/.venv");
    run(py[0], [...py[1], "-m", "venv", VENV]);
  }
  const req = readFileSync(join(BACKEND, "requirements.txt"));
  const hash = createHash("sha1").update(req).digest("hex");
  const stamp = join(VENV, ".observatory-installed");
  if (!existsSync(stamp) || readFileSync(stamp, "utf8") !== hash) {
    say("Installing Python packages (first run only)");
    run(VENV_PY, ["-m", "pip", "install", "--disable-pip-version-check", "-q", "-r", "requirements.txt"], { cwd: BACKEND });
    writeFileSync(stamp, hash);
  }
}

function initDatabase() {
  const where = process.env.DATABASE_URL ? "DATABASE_URL" : "backend/observatory.db (SQLite)";
  say(`Preparing database: ${where}`);
  run(VENV_PY, ["-m", "observatory.db", args.has("--reset-db") ? "reset" : "init",
    ...(args.has("--reset-db") ? ["--yes"] : [])], { cwd: BACKEND });
}

// ---- Frontend ---------------------------------------------------------------
function setupFrontend() {
  if (!existsSync(join(FRONTEND, "node_modules"))) {
    say("Installing frontend packages (first run only)");
    run(NPM, ["install", "--no-audit", "--no-fund"], { cwd: FRONTEND });
  }
}

// ---- Helpers ----------------------------------------------------------------
function portFree(port) {
  return new Promise((resolve) => {
    const s = net.createServer().once("error", () => resolve(false))
      .once("listening", () => s.close(() => resolve(true))).listen(port, "127.0.0.1");
  });
}

async function waitFor(url, ms = 30000) {
  const end = Date.now() + ms;
  while (Date.now() < end) {
    try { if ((await fetch(url)).ok) return true; } catch { /* not up yet */ }
    await new Promise((r) => setTimeout(r, 400));
  }
  return false;
}

function openBrowser(url) {
  const [cmd, a] = WIN ? ["cmd", ["/c", "start", "", url]]
    : process.platform === "darwin" ? ["open", [url]] : ["xdg-open", [url]];
  spawn(cmd, a, { stdio: "ignore", detached: true }).on("error", () => {}).unref();
}

// ---- Main -------------------------------------------------------------------
async function main() {
  const major = Number(process.versions.node.split(".")[0]);
  if (major < 18) fail(`Node 18 or newer is needed (you have ${process.versions.node}).`);

  setupBackend();
  setupFrontend();

  if (args.has("--benchmark")) {
    say("Scoring both methods over 20 generated datasets (about 30 seconds)");
    run(VENV_PY, ["-m", "observatory.benchmark"], { cwd: BACKEND });
    return say("Benchmark written to backend/observatory/data/benchmark.json");
  }

  if (args.has("--test")) {
    say("Backend tests");
    run(VENV_PY, ["-m", "pytest", "-q"], { cwd: BACKEND });
    say("Frontend tests");
    run(NPM, ["test"], { cwd: FRONTEND });
    return say("All tests passed.");
  }

  initDatabase();
  if (args.has("--setup-only")) return say("Setup done. Run npm start.");

  for (const [p, what] of [[API_PORT, "API_PORT"], [UI_PORT, "UI_PORT"]]) {
    if (!(await portFree(p))) fail(`Port ${p} is already in use. Close whatever is using it, or set ${what} to another port.`);
  }

  const children = [];
  const stopAll = () => { for (const c of children) if (!c.killed) { try { WIN ? spawnSync("taskkill", ["/pid", String(c.pid), "/T", "/F"]) : c.kill("SIGTERM"); } catch {} } };
  process.on("SIGINT", () => { say("Stopping"); stopAll(); process.exit(0); });
  process.on("SIGTERM", () => { stopAll(); process.exit(0); });

  const prefix = (name, color) => (buf) =>
    buf.toString().split(/\r?\n/).filter(Boolean).forEach((l) => console.log(`\x1b[${color}m${name}\x1b[0m ${l}`));

  say(`Starting backend on http://localhost:${API_PORT}`);
  const api = spawn(VENV_PY, ["-m", "uvicorn", "observatory.api:app", "--reload", "--port", String(API_PORT)], { cwd: BACKEND });
  children.push(api);
  api.stdout.on("data", prefix("api", "36"));
  api.stderr.on("data", prefix("api", "36"));
  api.on("exit", (code) => { if (code) { say(`Backend stopped (exit ${code})`); stopAll(); process.exit(code); } });

  if (!(await waitFor(`http://127.0.0.1:${API_PORT}/api/health`))) {
    stopAll();
    fail("The backend didn't start within 30 seconds. See the api lines above.");
  }

  say(`Starting frontend on http://localhost:${UI_PORT}`);
  // Run Vite's own script with Node directly (no npm wrapper) so stopping it is reliable.
  const viteBin = join(FRONTEND, "node_modules", "vite", "bin", "vite.js");
  const ui = spawn(process.execPath, [viteBin, "--port", String(UI_PORT), "--strictPort"], {
    cwd: FRONTEND, env: { ...process.env, VITE_API_TARGET: `http://127.0.0.1:${API_PORT}` },
  });
  children.push(ui);
  ui.stdout.on("data", prefix("web", "35"));
  ui.stderr.on("data", prefix("web", "35"));
  ui.on("exit", (code) => { if (code) { say(`Frontend stopped (exit ${code})`); stopAll(); process.exit(code); } });

  const url = `http://localhost:${UI_PORT}`;
  if (await waitFor(url)) {
    console.log(`\n  \x1b[1mProduct Observatory is running at ${url}\x1b[0m`);
    console.log(`  API docs: http://localhost:${API_PORT}/docs`);
    console.log(`  Ask the data: ${process.env.ANTHROPIC_API_KEY ? "Claude" : "built-in question router (set ANTHROPIC_API_KEY to use Claude)"}`);
    console.log("  Press Ctrl+C to stop.\n");
    if (!args.has("--no-open")) openBrowser(url);
  }
}

main();
