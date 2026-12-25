const { contextBridge, ipcRenderer } = require("electron");

const port = process.argv.find((a) => a.startsWith("--backend-port="))?.split("=")[1];

// The editor only learns where its server is.
contextBridge.exposeInMainWorld("bubblewright", {
  backendUrl: `http://127.0.0.1:${port}`,
});

// main.js ignores these messages from anything but the setup screen.
if (location.protocol === "file:")
  contextBridge.exposeInMainWorld("setup", {
    onChange: (listener) => ipcRenderer.on("setup", (_event, state) => listener(state)),
    begin: () => ipcRenderer.send("setup:begin"),
    openLog: () => ipcRenderer.send("setup:log"),
  });
