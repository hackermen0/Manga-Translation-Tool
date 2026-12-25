"""Run the server for the installed app: python desktop.py --port 50123

The app holds this process's input open. When the app closes, even by crashing,
the input ends and the server goes with it, so none is ever left running.
"""

import argparse
import os
import sys
import threading

import uvicorn


def stop_with_the_app() -> None:
    sys.stdin.buffer.read()
    os._exit(0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, required=True)
    port = parser.parse_args().port
    threading.Thread(target=stop_with_the_app, daemon=True).start()
    uvicorn.run("main:app", host="127.0.0.1", port=port)
