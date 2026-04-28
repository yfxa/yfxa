# Sketch to CAD

Sketch on your iPad and export clean, drafted CAD linework as DXF files that open directly in Rhino.

## How It Works

**No install required.** Open the web page, sketch with your finger or Apple Pencil, tap "Export DXF", and open the file in Rhino. Everything runs in your browser.

```
iPad Safari  →  Sketch  →  Vectorize (in browser)  →  Export DXF  →  Open in Rhino
```

## Quick Start

### Option 1: Open the HTML file directly

Open `static/index.html` in Safari on your iPad. You can:
- AirDrop the file to your iPad
- Host it on any static web server (GitHub Pages, Netlify, etc.)
- Email it to yourself and open in Safari

### Option 2: Serve locally (if you have a computer available)

```bash
cd static
python3 -m http.server 8080
```

Then open `http://<your-computer-ip>:8080` on your iPad.

## Drawing Tools

| Tool | Description |
|------|-------------|
| **Line** | Straight line from start to end point |
| **Poly** | Multi-segment polyline, simplified from your stroke |
| **Free** | Freehand curve with light simplification |
| **Circle** | Drag from center outward to set radius |
| **Arc** | Draw an arc through start, midpoint, and endpoint |
| **Rect** | Drag to create a rectangle |

## Features

- **Douglas-Peucker simplification** cleans up freehand strokes into clean linework
- **DXF export** generates standard DXF files that open in Rhino, AutoCAD, etc.
- **Layers** — assign strokes to Default, Construction, or Annotation layers
- **Snap to grid** for precise placement
- **Configurable scale** and units (mm, cm, m, inches, feet)
- **Undo** and **Clear** controls
- Works with **touch** and **Apple Pencil**

## Workflow with Rhino

1. Sketch on your iPad
2. Tap **Export DXF**
3. Transfer the .dxf file to your computer (AirDrop, iCloud, email, etc.)
4. Open in Rhino: `File → Open` or `File → Import`
5. Your sketch linework is now clean CAD geometry with layers intact

## Settings

Tap the gear icon to configure:
- **Scale** — pixels to CAD units ratio (default 0.1)
- **Units** — mm, cm, m, inches, or feet
- **Simplify strength** — how aggressively freehand strokes are cleaned up
- **Grid spacing** — visual grid density
- **Snap to grid** — lock points to grid intersections

## Advanced: Real-time sync with Rhino

For live sync (sketch appears in Rhino as you draw), the `sketch_to_cad/` Python package provides a WebSocket server and rhino3dm bridge. See the Python source for details.

```bash
pip install -r requirements.txt
python -m sketch_to_cad.server
```

## Requirements

- Any modern browser (Safari on iPad recommended)
- Rhino 7/8 (or any CAD software that reads DXF) for opening exports

## Rhino plugin: MultiPipe SubD Aggregate

`rhino_plugin/multipipe_subd_aggregate.py` is a Rhino 8 Python script that
tiles a "module" of curves across every face of a SubD surface and runs
`_MultiPipe` over the result, producing a smooth structural lattice that
follows the host SubD (similar to triangulated/woven SubD shells).

Run it in Rhino 8 with:

```
_-RunPythonScript "<path>/rhino_plugin/multipipe_subd_aggregate.py"
```

Pick the SubD, pick the module curves (drawn flat in XY), then enter a pipe
radius and per-face subdivision count. Endpoints that lie on the unit-cell
boundary line up with neighbouring faces, so MultiPipe builds continuous
joints across the surface.
