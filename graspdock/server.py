"""Serve the local console and stream the four MuJoCo views over WebSocket."""

import argparse
import asyncio
import json
import os
import time
import webbrowser

import mujoco as mj
import numpy as np
from websockets.asyncio.server import serve
from websockets.datastructures import Headers
from websockets.exceptions import ConnectionClosed
from websockets.http11 import Response

from . import ROOT
from .controller import Robot
from .gripper import GripperRobot

WEB = ROOT / "web"
STREAMS = {"/stream": Robot, "/stream/gripper": GripperRobot}
FILES = {
    "/gripper": ("console.html", "text/html"),
    "/gripper.webp": ("gripper.webp", "image/webp"),
    "/": ("index.html", "text/html"),
    "/console": ("console.html", "text/html"),
    "/g1.webp": ("g1.webp", "image/webp"),
    "/projects.css": ("projects.css", "text/css"),
    "/app.js": ("app.js", "text/javascript"),
    "/style.css": ("style.css", "text/css"),
}


def http(ws, req):
    if req.path in STREAMS:
        return None
    if req.path not in FILES:
        return ws.respond(404, "Not found")
    filename, mime = FILES[req.path]
    data = (WEB / filename).read_bytes()
    headers = Headers(
        {
            "Content-Type": mime if mime.startswith("image/") else mime + "; charset=utf-8",
            "Content-Length": str(len(data)),
            "Cache-Control": "no-store",
            "Connection": "close",
        }
    )
    return Response(200, "OK", headers, data)


async def session(ws):
    # One independent simulation per tab. No controller is connected to hardware.
    r = STREAMS[ws.request.path]()
    last = time.monotonic()
    sent = 0
    ping = last
    try:
        gl = mj.GLContext(1296, 908)
        gl.make_current()
        ctx = mj.MjrContext(r.m, mj.mjtFontScale.mjFONTSCALE_100)
        mj.mjr_setBuffer(mj.mjtFramebuffer.mjFB_OFFSCREEN, ctx)
        renderer = (
            mj.MjvScene(r.m, maxgeom=1500),
            mj.MjvOption(),
            ctx,
            np.empty((908, 1296, 3), dtype=np.uint8),
        )
        try:
            while True:
                now = time.monotonic()
                if now - ping > 2 and r.enabled:
                    r.hold()
                r.tick(now - last)
                last = now
                if r.dirty or now - sent > 1:
                    gl.make_current()
                    await ws.send(r.frame(renderer))
                    sent = now
                    r.dirty = False
                # Process input while waiting for the next simulation tick.
                deadline = max(now + 0.05, time.monotonic() + 0.003)
                while (wait := deadline - time.monotonic()) > 0:
                    try:
                        raw = await asyncio.wait_for(ws.recv(), wait)
                    except TimeoutError:
                        break
                    try:
                        msg = json.loads(raw)
                        if msg["op"] == "ping":
                            ping = time.monotonic()
                            await ws.send(raw)
                        else:
                            r.command(msg)
                    except (KeyError, TypeError, ValueError, OverflowError):
                        continue
        finally:
            gl.make_current()
            ctx.free()
            gl.free()
    except ConnectionClosed:
        pass
    finally:
        r.hold()


async def run(port, open_browser):
    url = f"http://127.0.0.1:{port}"
    async with serve(
        session,
        "127.0.0.1",
        port,
        process_request=http,
        origins=[url],
        max_size=1024,
        compression=None,
    ) as server:
        print(f"GraspDock  {url}", flush=True)
        if open_browser:
            webbrowser.open(url)
        await server.serve_forever()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8768, help="Local HTTP and WebSocket port")
    parser.add_argument("--no-browser", action="store_true", help="Do not open a browser tab")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("Enter a port between 1 and 65535")
    try:
        asyncio.run(run(args.port, not args.no_browser and not os.getenv("G1_NO_BROWSER")))
    except KeyboardInterrupt:
        pass
    except OSError as exc:
        parser.exit(1, f"{exc}\nTry a different port with --port.\n")
