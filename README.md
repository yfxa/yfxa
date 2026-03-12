# Sketch-to-CAD: iPad to Rhino Live Linework

Sketch on your iPad over WiFi and see clean, drafted CAD linework appear in Rhino in real time.

## How It Works

```
iPad (Safari)  ──WiFi/WebSocket──▶  Python Server  ──▶  .3dm File  ──▶  Rhino (live reload)
```

1. **iPad** — Open a URL in Safari. Draw with touch using line, polyline, freehand, circle, and arc tools.
2. **Server** — A Python server receives strokes via WebSocket, runs Douglas-Peucker simplification and geometric fitting, and writes clean curves to a `.3dm` file.
3. **Rhino** — A companion script inside Rhino polls the `.3dm` file and live-reloads geometry into your model.

## Quick Start

### 1. Install

```bash
pip install -r requirements.txt
```

### 2. Start the server

```bash
python -m sketch_to_cad.server
```

You'll see output like:

```
  Sketch-to-CAD Server Running
  Sketch UI : http://192.168.1.42:8080
  WebSocket : ws://192.168.1.42:8081
  Rhino file: /path/to/sketch_output.3dm
```

### 3. Connect your iPad

Open the **Sketch UI** URL on your iPad's browser (Safari). Make sure your iPad and computer are on the same WiFi network. The status indicator in the top-right should turn green ("Connected").

### 4. Set up live reload in Rhino

**Option A: RhinoPython script**

1. In Rhino, go to `Tools > PythonScript > Edit`
2. Open `rhino_plugin/live_reload.py`
3. Set `FILE_PATH` to match your `--output` path
4. Run the script

**Option B: Grasshopper timer**

1. Open Grasshopper
2. Add a GhPython component, paste `rhino_plugin/grasshopper_timer.py`
3. Connect a Timer component (500ms interval)
4. Set the `file_path` input to your `.3dm` output path

### 5. Draw!

Sketch on your iPad. Lines appear in Rhino.

## Drawing Tools

| Tool | Description |
|------|-------------|
| **Line** | Straight line from start to end point |
| **Polyline** | Multi-segment line, simplified from your stroke |
| **Freehand** | Free-form curve with light simplification |
| **Circle** | Drag from center outward to set radius |
| **Arc** | Draw an arc — uses start, midpoint, and endpoint |

## Configuration

```bash
python -m sketch_to_cad.server --help
```

| Flag | Default | Description |
|------|---------|-------------|
| `--host` | `0.0.0.0` | Bind address |
| `--http-port` | `8080` | Port for the iPad sketch UI |
| `--ws-port` | `8081` | Port for WebSocket communication |
| `--output` | `sketch_output.3dm` | Output Rhino file path |
| `--scale` | `0.1` | Pixels-to-Rhino-units scale factor |
| `-v` | off | Verbose logging |

## Architecture

```
static/index.html          iPad sketch UI (HTML5 Canvas + touch + WebSocket)
sketch_to_cad/
  server.py                HTTP + WebSocket server
  vectorizer.py            Stroke simplification & geometric fitting
  rhino_bridge.py          rhino3dm file writer
rhino_plugin/
  live_reload.py           RhinoPython polling script for Rhino
  grasshopper_timer.py     GhPython component for Grasshopper
```

## Requirements

- Python 3.9+
- Rhino 7 or 8 (for live reload)
- iPad and computer on the same WiFi network
