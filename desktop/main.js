const {
  app,
  BrowserWindow,
  dialog,
  ipcMain,
  Menu,
  net,
  protocol,
  shell,
} = require("electron");
const fs = require("fs");
const path = require("path");
const { pathToFileURL } = require("url");
const { Runtime, freePort } = require("./runtime");

const BUILD_DIR = path.join(__dirname, "..", "Frontend", "build");
const EDITOR = "app://manga/";

// The installed app brings its own server. From source, `npm start` runs one on port 8000.
const runtime = app.isPackaged ? new Runtime(process.resourcesPath) : null;
if (runtime) app.setPath("userData", path.join(runtime.dataDir, "window"));

let win = null;
let quitting = false;

// SvelteKit uses absolute URLs such as /editor and /fonts/..., which cannot
// resolve over file://, so the static build is served from its own origin.
protocol.registerSchemesAsPrivileged([
  {
    scheme: "app",
    privileges: { standard: true, secure: true, supportFetchAPI: true },
  },
]);

function resolveBuildFile(url) {
  const pathname = decodeURIComponent(new URL(url).pathname);
  const file = path.join(BUILD_DIR, pathname);
  if (file !== BUILD_DIR && !file.startsWith(BUILD_DIR + path.sep)) return null;
  const candidates = [file, `${file}.html`, path.join(file, "index.html")];
  return candidates.find((f) => fs.existsSync(f) && fs.statSync(f).isFile());
}

function createWindow(port) {
  win = new BrowserWindow({
    width: 1280,
    height: 800,
    minWidth: 900,
    minHeight: 600,
    show: false,
    title: "Bubblewright",
    webPreferences: runtime
      ? {
          preload: path.join(__dirname, "preload.js"),
          additionalArguments: [`--backend-port=${port}`],
        }
      : {},
  });
  win.once("ready-to-show", () => win.show());
  win.on("closed", () => (win = null));

  // Links to other websites belong in the user's browser, not in this window.
  win.webContents.setWindowOpenHandler(({ url }) => {
    if (url.startsWith("https://")) shell.openExternal(url);
    return { action: "deny" };
  });
  win.webContents.on("will-navigate", (event, url) => {
    if (!url.startsWith(EDITOR)) event.preventDefault();
  });
}

function show(state) {
  win?.webContents.send("setup", state);
}

async function startEditor(port) {
  show({ stage: "starting" });
  await runtime.start(port, () => serverStopped(port));
  await win?.loadURL(EDITOR);
}

async function serverStopped(port) {
  if (quitting) return;
  const { response } = await dialog.showMessageBox({
    type: "error",
    title: "Bubblewright",
    message: "The part of Bubblewright that works on your pages has stopped.",
    detail: "Your saved work is safe. Restart it to go on.",
    buttons: ["Restart", "Quit"],
    cancelId: 1,
  });
  if (response === 1) return app.quit();
  try {
    await runtime.start(port, () => serverStopped(port));
  } catch {
    serverStopped(port);
  }
}

async function openInstalledApp() {
  const port = await freePort();
  createWindow(port);
  Menu.setApplicationMenu(null);

  let busy = false;
  const attempt = async (work) => {
    if (busy) return;
    busy = true;
    try {
      await work();
      await startEditor(port);
    } catch (error) {
      runtime.log(error.stack ?? String(error));
      show({ stage: "failed", message: error.message });
    } finally {
      busy = false;
    }
  };
  const fromSetup = (work) => (event) => {
    if (event.senderFrame?.url.startsWith("file:")) work();
  };
  ipcMain.on("setup:begin", fromSetup(() => attempt(() => runtime.install(show))));
  ipcMain.on("setup:log", fromSetup(() => shell.openPath(runtime.logFile)));

  await win.loadFile(path.join(__dirname, "setup.html"));
  if (runtime.isReady()) attempt(async () => {});
  else show({ stage: "welcome", update: runtime.wasInstalled() });
}

if (runtime && !app.requestSingleInstanceLock()) {
  app.quit();
} else {
  app.on("second-instance", () => {
    if (win?.isMinimized()) win.restore();
    win?.focus();
  });

  app.whenReady().then(() => {
    protocol.handle("app", (request) => {
      const file = resolveBuildFile(request.url);
      return file
        ? net.fetch(pathToFileURL(file).toString())
        : new Response("Not found", { status: 404 });
    });

    if (runtime) {
      openInstalledApp();
      return;
    }

    const open = () => {
      createWindow();
      win.loadURL(EDITOR);
    };
    open();
    app.on("activate", () => {
      if (BrowserWindow.getAllWindows().length === 0) open();
    });
  });
}

app.on("before-quit", () => {
  quitting = true;
  runtime?.stop();
});

app.on("window-all-closed", () => {
  if (runtime || process.platform != "darwin") {
    app.quit();
  }
});
