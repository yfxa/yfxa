"""
Rhino / Grasshopper Python script for live-reloading the .3dm sketch file.

Usage:
  1. Open Rhino
  2. Run EditPythonScript (or use a GhPython / RhinoPython component)
  3. Paste this script and set FILE_PATH to your sketch_output.3dm path
  4. Run — it will poll the file and import new geometry as it changes

Alternatively, use the Grasshopper timer component with a GhPython node
to call reload_sketch() on an interval.
"""

import os
import time
import rhinoscriptsyntax as rs
import Rhino
import scriptcontext as sc

# --- Configuration ---
FILE_PATH = r"sketch_output.3dm"  # Adjust to your output path
POLL_INTERVAL = 0.5  # seconds


def reload_sketch(filepath=FILE_PATH):
    """
    Check if the .3dm file has been modified and re-import its contents.
    Call this from a Grasshopper timer or a looping script.
    """
    state_key = "sketch_to_cad_mtime"
    state_guids = "sketch_to_cad_guids"

    if not os.path.exists(filepath):
        return

    mtime = os.path.getmtime(filepath)
    prev_mtime = sc.sticky.get(state_key, 0)

    if mtime <= prev_mtime:
        return  # No changes

    sc.sticky[state_key] = mtime

    # Delete previously imported objects
    old_guids = sc.sticky.get(state_guids, [])
    for guid in old_guids:
        rs.DeleteObject(guid)
    sc.sticky[state_guids] = []

    # Import fresh geometry from the file
    imported = rs.Command(
        '-_Import "{}" _Enter'.format(filepath), echo=False
    )

    if imported:
        # Collect the newly imported objects (they'll be selected)
        new_guids = rs.LastCreatedObjects()
        if new_guids:
            sc.sticky[state_guids] = list(new_guids)
            rs.UnselectAllObjects()

    rs.Redraw()


def run_polling_loop():
    """Blocking loop that polls the file. Use in EditPythonScript."""
    print("Sketch-to-CAD live reload started.")
    print("Watching: {}".format(os.path.abspath(FILE_PATH)))
    print("Press Esc in Rhino to stop.")

    while True:
        reload_sketch()
        Rhino.RhinoApp.Wait()
        time.sleep(POLL_INTERVAL)

        if rs.GetPlugInObject("RhinoScript") is None:
            break


if __name__ == "__main__":
    run_polling_loop()
