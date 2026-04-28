"""
MultiPipe SubD Aggregate
========================
Rhino 8 Python script: aggregates a "module" of curves over every face of a
SubD surface and runs _MultiPipe on the result, producing a smooth SubD
lattice that follows the host surface — the structural-pattern style shown
in the reference image.

Workflow inside Rhino 8:
  1. Run the script (see "Install" below).
  2. Pick the host SubD (typically a quad-dominant SubD, e.g. a thickened
     beam or shell).
  3. Pick the curves of one "module". Draw them flat in the world XY plane;
     their XY bounding box is treated as the unit cell that maps onto each
     SubD face.
     - Curve endpoints that touch the unit-cell boundary (u=0/1 or v=0/1)
       will line up with the matching boundary on neighbouring faces, so
       MultiPipe produces continuous junctions there.
  4. Enter a pipe radius and (optionally) the per-face subdivision count.
  5. The script morphs the module onto every face, welds shared endpoints
     within document tolerance, and calls _MultiPipe.

Install (any one of these):
  - Quick run:  _-RunPythonScript "<path>/multipipe_subd_aggregate.py"
  - Alias:      Tools > Options > Aliases, e.g. alias "MPSubD" ->
                ! _-RunPythonScript "<path>/multipipe_subd_aggregate.py"
  - Toolbar:    add a button whose command runs the alias above.

Tested on Rhino 8 (CPython 3 / IronPython both work).
"""

import Rhino
import Rhino.Geometry as rg
import scriptcontext as sc
import rhinoscriptsyntax as rs
import System


# --- Tunables ---------------------------------------------------------------

SAMPLES_PER_CURVE = 24   # bilinear-morph resolution per module curve
WELD_TOL_FACTOR = 5      # weld tolerance = doc_tol * this (clusters endpoints)


# --- Module-curve unit-cell -------------------------------------------------

def _module_bbox(curves):
    """XY bounding box (xmin, ymin, dx, dy) of all module curves."""
    bb = rg.BoundingBox.Empty
    for c in curves:
        bb.Union(c.GetBoundingBox(True))
    if not bb.IsValid:
        return None
    xmin, ymin = bb.Min.X, bb.Min.Y
    dx = max(bb.Max.X - xmin, 1e-9)
    dy = max(bb.Max.Y - ymin, 1e-9)
    return xmin, ymin, dx, dy


def _curve_to_uv_samples(curve, xmin, ymin, dx, dy, n):
    """Sample the curve and project XY into normalized [0,1]^2 cell coords."""
    dom = curve.Domain
    t0, t1 = dom.T0, dom.T1
    uv = []
    for i in range(n):
        s = i / float(n - 1)
        p = curve.PointAt(t0 + s * (t1 - t0))
        u = (p.X - xmin) / dx
        v = (p.Y - ymin) / dy
        uv.append((min(1.0, max(0.0, u)), min(1.0, max(0.0, v))))
    return uv


# --- Per-face morph ---------------------------------------------------------

def _morph_uv_to_surface(uv_samples, srf):
    """Map [0,1]^2 samples to surface domain and build an interpolated curve."""
    du = srf.Domain(0)
    dv = srf.Domain(1)
    pts = []
    for u, v in uv_samples:
        pts.append(srf.PointAt(du.T0 + u * (du.T1 - du.T0),
                               dv.T0 + v * (dv.T1 - dv.T0)))
    if len(pts) < 2:
        return None
    return rg.Curve.CreateInterpolatedCurve(pts, 3)


def _tile_offsets(n):
    """Yield (u0, v0, du, dv) tiles that subdivide [0,1]^2 into n*n cells."""
    step = 1.0 / n
    for i in range(n):
        for j in range(n):
            yield i * step, j * step, step, step


# --- Endpoint welding -------------------------------------------------------

def _weld_endpoints(curves, tol):
    """Snap nearby curve endpoints to a shared point so MultiPipe sees a joint.

    Greedy single-link clustering on the 2*N endpoints. For tens of thousands
    of curves a spatial hash would be faster, but at the scales we generate
    here the O(N*K) cost is fine.
    """
    centers = []
    counts = []
    cluster_for = []  # one entry per (curve, end), in order

    for c in curves:
        for p in (c.PointAtStart, c.PointAtEnd):
            match = -1
            for k, cp in enumerate(centers):
                if p.DistanceTo(cp) <= tol:
                    match = k
                    break
            if match < 0:
                centers.append(rg.Point3d(p))
                counts.append(1)
                cluster_for.append(len(centers) - 1)
            else:
                m = counts[match]
                cp = centers[match]
                centers[match] = rg.Point3d(
                    (cp.X * m + p.X) / (m + 1),
                    (cp.Y * m + p.Y) / (m + 1),
                    (cp.Z * m + p.Z) / (m + 1),
                )
                counts[match] = m + 1
                cluster_for.append(match)

    welded = []
    for ci, c in enumerate(curves):
        nc = c.DuplicateCurve()
        nc.SetStartPoint(centers[cluster_for[2 * ci]])
        nc.SetEndPoint(centers[cluster_for[2 * ci + 1]])
        welded.append(nc)
    return welded


# --- Selection helpers ------------------------------------------------------

def _pick_subd():
    g = Rhino.Input.Custom.GetObject()
    g.SetCommandPrompt("Select host SubD surface")
    g.GeometryFilter = Rhino.DocObjects.ObjectType.SubD
    g.SubObjectSelect = False
    if g.Get() != Rhino.Input.GetResult.Object:
        return None
    geo = g.Object(0).Geometry()
    return geo if isinstance(geo, rg.SubD) else None


def _pick_module_curves():
    g = Rhino.Input.Custom.GetObject()
    g.SetCommandPrompt("Select module curves (drawn flat in XY)")
    g.GeometryFilter = Rhino.DocObjects.ObjectType.Curve
    g.GroupSelect = True
    g.SubObjectSelect = False
    if g.GetMultiple(1, 0) != Rhino.Input.GetResult.Object:
        return []
    out = []
    for i in range(g.ObjectCount):
        c = g.Object(i).Curve()
        if c is not None:
            out.append(c.DuplicateCurve())
    return out


# --- Main -------------------------------------------------------------------

def main():
    tol = sc.doc.ModelAbsoluteTolerance

    subd = _pick_subd()
    if subd is None:
        return

    module_curves = _pick_module_curves()
    if not module_curves:
        return

    radius = rs.GetReal("MultiPipe radius", 0.2, 1e-4, 1e6)
    if radius is None:
        return

    subdivisions = rs.GetInteger(
        "Per-face tile subdivisions (1 = one module per face)", 1, 1, 8)
    if subdivisions is None:
        subdivisions = 1

    bb = _module_bbox(module_curves)
    if bb is None:
        print("Module curves have no usable bounding box.")
        return
    xmin, ymin, dx, dy = bb

    base_uv = [
        _curve_to_uv_samples(c, xmin, ymin, dx, dy, SAMPLES_PER_CURVE)
        for c in module_curves
    ]

    brep = subd.ToBrep(rg.SubDToBrepOptions.Default)
    if brep is None or brep.Faces.Count == 0:
        print("Could not extract limit-surface faces from the SubD.")
        return

    aggregated = []
    for face in brep.Faces:
        srf = face.UnderlyingSurface()
        if srf is None:
            continue
        for u0, v0, du_, dv_ in _tile_offsets(subdivisions):
            for uv in base_uv:
                tiled = [(u0 + u * du_, v0 + v * dv_) for (u, v) in uv]
                nc = _morph_uv_to_surface(tiled, srf)
                if nc is not None:
                    aggregated.append(nc)

    if not aggregated:
        print("No curves were generated.")
        return

    aggregated = _weld_endpoints(aggregated, tol * WELD_TOL_FACTOR)

    guids = []
    for c in aggregated:
        gid = sc.doc.Objects.AddCurve(c)
        if gid != System.Guid.Empty:
            guids.append(gid)
    sc.doc.Views.Redraw()

    if not guids:
        print("Failed to add aggregated curves to the document.")
        return

    rs.UnselectAllObjects()
    rs.SelectObjects(guids)
    rs.Command(
        '_-MultiPipe _Radius {0} _Segmented=_No _Enter'.format(radius),
        echo=False,
    )

    sc.doc.Views.Redraw()
    print("Aggregated {0} curves over {1} faces; ran MultiPipe (r={2}).".format(
        len(guids), brep.Faces.Count, radius))


if __name__ == "__main__":
    main()
