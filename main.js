const { app, BrowserWindow, net, protocol } = require("electron");
const fs = require("fs");
const path = require("path");
const { pathToFileURL } = require("url");

const BUILD_DIR = path.join(__dirname, "Frontend", "build");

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

function createWindow() {
  const win = new BrowserWindow({ width: 1280, height: 800 });
  win.loadURL("app://manga/");
}

app.whenReady().then(() => {
  protocol.handle("app", (request) => {
    const file = resolveBuildFile(request.url);
    return file
      ? net.fetch(pathToFileURL(file).toString())
      : new Response("Not found", { status: 404 });
  });

  createWindow();

  app.on("activate", () => {
    if (BrowserWindow.getAllWindows().length === 0) {
      createWindow();
    }
  });
});

app.on("window-all-closed", () => {
  if (process.platform != "darwin") {
    app.quit();
  }
});
