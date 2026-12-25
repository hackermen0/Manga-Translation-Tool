// Installs and runs the Python server of the installed app.
//
// The installer only holds the app's own code and uv, a small tool that fetches
// Python and its packages. They go into one folder in the user's profile:
//
//   env, python, models   everything downloaded; removed by the uninstaller
//   workspaces            the user's projects; never removed
//   logs                  setup.log and server.log

const { spawn } = require("child_process");
const crypto = require("crypto");
const fs = require("fs");
const nodeNet = require("net");
const path = require("path");
const readline = require("readline");

const PYTHON = "3.12";
const SPACE_NEEDED = 5e9; // while installing; about half of it stays
const START_TIMEOUT = 120_000;

function freePort() {
  return new Promise((resolve, reject) => {
    const probe = nodeNet.createServer();
    probe.once("error", reject);
    probe.listen(0, "127.0.0.1", () => {
      const { port } = probe.address();
      probe.close(() => resolve(port));
    });
  });
}

function answers(port) {
  return new Promise((resolve) => {
    const socket = nodeNet.connect(port, "127.0.0.1");
    socket.once("connect", () => resolve(true) || socket.destroy());
    socket.once("error", () => resolve(false) || socket.destroy());
  });
}

/** Turns uv's messages into progress, weighing each package by its size. */
class PackageProgress {
  constructor() {
    this.sizes = new Map();
    this.done = 0;
  }

  read(line) {
    const started = line.match(/^\s*Downloading (\S+) \(([\d.]+)\s?([KMG])iB\)/);
    if (started) {
      const [, name, size, unit] = started;
      this.sizes.set(name, size * { K: 1 / 1024, M: 1, G: 1024 }[unit]);
    }
    const finished = line.match(/^\s*Downloaded (\S+)/);
    if (finished) this.done += this.sizes.get(finished[1]) ?? 0;
    const total = [...this.sizes.values()].reduce((sum, size) => sum + size, 0);
    return { done: Math.round(this.done), total: Math.round(total) };
  }
}

class Runtime {
  constructor(resources, dataDir) {
    this.dataDir =
      dataDir ??
      process.env.BUBBLEWRIGHT_DATA_DIR ??
      path.join(process.env.LOCALAPPDATA ?? require("os").homedir(), "Bubblewright");
    this.backend = path.join(resources, "backend");
    this.uv = path.join(resources, "uv.exe");
    this.lock = path.join(resources, "requirements.lock");
    this.python = path.join(this.dataDir, "env", "Scripts", "python.exe");
    this.marker = path.join(this.dataDir, "ready.json");
    this.logFile = path.join(this.dataDir, "logs", "setup.log");
    this.server = null;
    this.child = null;
  }

  /** Changes whenever an update needs other packages or models. */
  version() {
    const hash = crypto.createHash("sha256").update(PYTHON);
    for (const file of [
      this.lock,
      path.join(this.backend, "download_models.py"),
      path.join(this.backend, "desktop_setup.py"),
    ])
      hash.update(fs.readFileSync(file));
    return hash.digest("hex");
  }

  wasInstalled() {
    return fs.existsSync(this.marker);
  }

  isReady() {
    try {
      const { version } = JSON.parse(fs.readFileSync(this.marker, "utf8"));
      return version === this.version() && fs.existsSync(this.python);
    } catch {
      return false;
    }
  }

  log(text) {
    fs.mkdirSync(path.dirname(this.logFile), { recursive: true });
    fs.appendFileSync(this.logFile, `${new Date().toISOString()} ${text}\n`);
  }

  environment() {
    const inherited = { ...process.env };
    // Another Python on this computer must not lend its packages or settings.
    for (const name of Object.keys(inherited))
      if (/^(PYTHON|UV_|PIP_|VIRTUAL_ENV|CONDA)/i.test(name)) delete inherited[name];
    const inside = (...parts) => path.join(this.dataDir, ...parts);
    return {
      ...inherited,
      BUBBLEWRIGHT_DATA_DIR: this.dataDir,
      HF_HOME: inside("models", "huggingface"),
      HF_HUB_DISABLE_TELEMETRY: "1",
      HF_HUB_DISABLE_SYMLINKS_WARNING: "1",
      YOLO_CONFIG_DIR: inside("models"),
      YOLO_OFFLINE: "true", // no usage reports, and no packages added on its own
      YOLO_AUTOINSTALL: "false",
      PYTHONUTF8: "1",
      PYTHONUNBUFFERED: "1",
      PYTHONNOUSERSITE: "1",
      PYTHONPYCACHEPREFIX: inside("cache", "python"),
      UV_CACHE_DIR: inside("cache", "uv"),
      UV_PYTHON_INSTALL_DIR: inside("python"),
      UV_NO_CONFIG: "1",
      UV_MANAGED_PYTHON: "1",
      UV_NO_PROGRESS: "1",
    };
  }

  /** Run a command to its end, passing on each line. Fails with `problem` if it fails. */
  run(command, args, problem, onLine = () => {}) {
    this.log(`> ${path.basename(command)} ${args.join(" ")}`);
    return new Promise((resolve, reject) => {
      const child = spawn(command, args, {
        cwd: this.backend,
        env: this.environment(),
        windowsHide: true,
        stdio: ["ignore", "pipe", "pipe"],
      });
      this.child = child;
      for (const stream of [child.stdout, child.stderr])
        readline.createInterface({ input: stream }).on("line", (line) => {
          if (!line.startsWith("{")) this.log(line);
          onLine(line);
        });
      child.once("error", (error) => {
        this.log(String(error));
        reject(new Error(problem));
      });
      child.once("close", (code) => {
        this.child = null;
        code === 0 ? resolve() : reject(new Error(problem));
      });
    });
  }

  /** Download everything. Safe to repeat: finished downloads are kept. */
  async install(onProgress) {
    fs.mkdirSync(this.dataDir, { recursive: true });
    const disk = fs.statfsSync(this.dataDir);
    const free = disk.bavail * disk.bsize;
    this.log(`Setting up in ${this.dataDir} with ${(free / 1e9).toFixed(1)} GB free`);
    if (free < SPACE_NEEDED && !this.wasInstalled())
      throw new Error(
        `Setting up needs 5 GB of free space, and this drive has ${(free / 1e9).toFixed(1)} GB. Free some space, then try again.`,
      );
    fs.rmSync(this.marker, { force: true });

    const connection = "Check your internet connection, then try again.";
    onProgress({ stage: "installing", step: "python" });
    if (!fs.existsSync(this.python))
      await this.run(
        this.uv,
        ["venv", "--clear", "--python", PYTHON, path.join(this.dataDir, "env")],
        `Python could not be downloaded. ${connection}`,
      );

    onProgress({ stage: "installing", step: "packages" });
    const packages = new PackageProgress();
    await this.run(
      this.uv,
      ["pip", "sync", "--require-hashes", "--python", this.python, this.lock],
      `Some of the tools could not be downloaded. ${connection}`,
      (line) =>
        onProgress({ stage: "installing", step: "packages", ...packages.read(line) }),
    );

    onProgress({ stage: "installing", step: "models" });
    await this.run(
      this.python,
      ["desktop_setup.py"],
      `The models that read and clean pages could not be set up. ${connection}`,
      (line) => {
        try {
          onProgress({ stage: "installing", ...JSON.parse(line) });
        } catch {
          // An ordinary message, which is in the log.
        }
      },
    );

    fs.writeFileSync(this.marker, JSON.stringify({ version: this.version() }));
    // Only needed to go on after an interruption. The packages themselves are in env.
    fs.rmSync(path.join(this.dataDir, "cache", "uv"), { recursive: true, force: true });
    this.log("Setup finished");
  }

  /** Start the server and wait until it answers. `onExit` hears if it stops later. */
  async start(port, onExit) {
    const file = path.join(this.dataDir, "logs", "server.log");
    fs.mkdirSync(path.dirname(file), { recursive: true });
    const output = fs.openSync(file, "w");
    const server = spawn(this.python, ["desktop.py", "--port", String(port)], {
      cwd: path.join(this.backend, "Server"),
      env: { ...this.environment(), HF_HUB_OFFLINE: "1" },
      windowsHide: true,
      // Its input stays open for as long as this app runs; see desktop.py.
      stdio: ["pipe", output, output],
    });
    fs.closeSync(output);
    this.server = server;
    server.stdin.on("error", () => {});

    let ended = false;
    let running = false;
    const end = () => {
      if (ended) return;
      ended = true;
      if (this.server === server) this.server = null;
      if (running) onExit();
    };
    server.once("error", end);
    server.once("exit", end);

    const deadline = Date.now() + START_TIMEOUT;
    while (!(await answers(port))) {
      if (ended || Date.now() > deadline) {
        this.stop();
        const last = fs.readFileSync(file, "utf8").slice(-2000);
        this.log(`The server did not start:\n${last}`);
        throw new Error(
          "Bubblewright could not start. Try again, or set it up again if this keeps happening.",
        );
      }
      await new Promise((resolve) => setTimeout(resolve, 200));
    }
    running = true;
  }

  stop() {
    this.server?.stdin.end();
    this.server = null;
    if (this.child?.pid)
      spawn("taskkill", ["/pid", String(this.child.pid), "/t", "/f"], { windowsHide: true });
  }
}

module.exports = { Runtime, PackageProgress, freePort };
