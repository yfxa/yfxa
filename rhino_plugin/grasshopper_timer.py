"""
GhPython component script for Grasshopper live reload.

Setup in Grasshopper:
  1. Add a GhPython component
  2. Paste this script
  3. Connect a Timer component (set to 500ms) to trigger updates
  4. Set 'file_path' input to your sketch_output.3dm location

Inputs:
  file_path (str): Path to the .3dm file
  trigger (bool): Connected to a Timer for periodic updates

Outputs:
  status (str): Current status message
  count (int): Number of imported objects
"""

import os
import Rhino
import rhinoscriptsyntax as rs
import scriptcontext as sc


def main(file_path, trigger):
    if not file_path or not os.path.exists(file_path):
        return "File not found", 0

    state_key = "sketch_to_cad_gh_mtime"
    state_guids = "sketch_to_cad_gh_guids"

    mtime = os.path.getmtime(file_path)
    prev_mtime = sc.sticky.get(state_key, 0)

    if mtime <= prev_mtime:
        guids = sc.sticky.get(state_guids, [])
        return "Up to date", len(guids)

    sc.sticky[state_key] = mtime

    # Remove old objects
    old_guids = sc.sticky.get(state_guids, [])
    for guid in old_guids:
        rs.DeleteObject(guid)

    # Import new geometry
    rs.Command('-_Import "{}" _Enter'.format(file_path), echo=False)
    new_guids = rs.LastCreatedObjects() or []
    sc.sticky[state_guids] = list(new_guids)
    rs.UnselectAllObjects()

    return "Reloaded ({} objects)".format(len(new_guids)), len(new_guids)


status, count = main(file_path, trigger)
