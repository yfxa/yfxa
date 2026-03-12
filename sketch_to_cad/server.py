"""
WebSocket server and HTTP file server for Sketch-to-CAD.

Serves the iPad sketching interface over HTTP and receives strokes
via WebSocket, then forwards vectorized geometry to Rhino.
"""

import asyncio
import http.server
import json
import logging
import os
import socket
import threading
from pathlib import Path

import websockets

from sketch_to_cad.vectorizer import vectorize_stroke
from sketch_to_cad.rhino_bridge import RhinoBridge

logger = logging.getLogger("sketch_to_cad")

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


class SketchServer:
    """Manages the HTTP + WebSocket servers and Rhino bridge."""

    def __init__(self, host="0.0.0.0", http_port=8080, ws_port=8081,
                 rhino_file="sketch_output.3dm", scale=1.0):
        self.host = host
        self.http_port = http_port
        self.ws_port = ws_port
        self.rhino_bridge = RhinoBridge(rhino_file, scale=scale)
        self.clients = set()

    # ---- WebSocket handler ----

    async def ws_handler(self, websocket):
        self.clients.add(websocket)
        remote = websocket.remote_address
        logger.info("Client connected: %s", remote)

        try:
            async for raw in websocket:
                try:
                    msg = json.loads(raw)
                except json.JSONDecodeError:
                    continue

                await self._handle_message(msg, websocket)
        except websockets.ConnectionClosed:
            pass
        finally:
            self.clients.discard(websocket)
            logger.info("Client disconnected: %s", remote)

    async def _handle_message(self, msg, websocket):
        msg_type = msg.get("type")

        if msg_type == "stroke_complete":
            self._process_stroke(msg)
            await websocket.send(json.dumps({"type": "ack"}))

        elif msg_type == "stroke_progress":
            # Live preview — vectorize but don't commit to the file yet.
            # A future enhancement could push preview geometry to Rhino.
            pass

        elif msg_type == "undo":
            self.rhino_bridge.undo()
            await websocket.send(json.dumps({"type": "ack"}))

        elif msg_type == "clear":
            self.rhino_bridge.clear()
            await websocket.send(json.dumps({"type": "ack"}))

    def _process_stroke(self, msg):
        """Vectorize a completed stroke and push it to Rhino."""
        points = msg.get("points", [])
        tool = msg.get("tool", "freehand")
        layer = msg.get("layer", "Default")
        canvas_w = msg.get("canvas_width", 1024)
        canvas_h = msg.get("canvas_height", 768)

        if len(points) < 2:
            return

        curves = vectorize_stroke(points, tool, canvas_w, canvas_h)
        for curve_data in curves:
            self.rhino_bridge.add_curve(curve_data, layer)

        self.rhino_bridge.save()
        logger.info("Processed %s stroke -> %d curve(s)", tool, len(curves))

    # ---- HTTP server (serves the iPad UI) ----

    def _start_http_server(self):
        """Run a simple HTTP server in a background thread."""
        handler = _make_handler(STATIC_DIR)
        httpd = http.server.HTTPServer((self.host, self.http_port), handler)
        httpd.serve_forever()

    # ---- Main entry point ----

    async def run(self):
        # Start HTTP server in a thread
        http_thread = threading.Thread(target=self._start_http_server, daemon=True)
        http_thread.start()

        local_ip = _get_local_ip()
        logger.info("=" * 56)
        logger.info("  Sketch-to-CAD Server Running")
        logger.info("  Sketch UI : http://%s:%d", local_ip, self.http_port)
        logger.info("  WebSocket : ws://%s:%d", local_ip, self.ws_port)
        logger.info("  Rhino file: %s", self.rhino_bridge.filepath)
        logger.info("=" * 56)
        logger.info("  Open the Sketch UI URL on your iPad to start drawing.")
        logger.info("=" * 56)

        async with websockets.serve(self.ws_handler, self.host, self.ws_port):
            await asyncio.Future()  # run forever


def _make_handler(static_dir):
    """Create an HTTP request handler class that serves from static_dir."""

    class Handler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(static_dir), **kwargs)

        def log_message(self, format, *args):
            logger.debug("HTTP: " + format, *args)

    return Handler


def _get_local_ip():
    """Best-effort detection of the machine's LAN IP."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Sketch-to-CAD Server")
    parser.add_argument("--host", default="0.0.0.0", help="Bind address (default: 0.0.0.0)")
    parser.add_argument("--http-port", type=int, default=8080, help="HTTP port (default: 8080)")
    parser.add_argument("--ws-port", type=int, default=8081, help="WebSocket port (default: 8081)")
    parser.add_argument("--output", default="sketch_output.3dm", help="Output .3dm file path")
    parser.add_argument("--scale", type=float, default=0.1,
                        help="Scale factor: canvas pixels to Rhino units (default: 0.1)")
    parser.add_argument("-v", "--verbose", action="store_true", help="Verbose logging")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%H:%M:%S",
    )

    server = SketchServer(
        host=args.host,
        http_port=args.http_port,
        ws_port=args.ws_port,
        rhino_file=args.output,
        scale=args.scale,
    )
    asyncio.run(server.run())


if __name__ == "__main__":
    main()
