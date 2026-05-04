#!/usr/bin/env node

const { spawn } = require("node:child_process");
const path = require("node:path");

process.env.EXPO_NO_DEPENDENCY_VALIDATION = "1";
process.env.EXPO_NO_TELEMETRY = "1";

const expoCli = path.join(__dirname, "..", "node_modules", "expo", "bin", "cli");
const child = spawn(process.execPath, [expoCli, "start", ...process.argv.slice(2)], {
  cwd: path.join(__dirname, ".."),
  env: process.env,
  stdio: "inherit",
});

child.on("exit", (code, signal) => {
  if (signal) {
    process.kill(process.pid, signal);
    return;
  }

  process.exit(code ?? 1);
});
