"""step_boxes.py -- write a simple STEP (AP214) 3D model made of coloured axis-aligned boxes, for parts with no vendor model.

    from step_boxes import write_step
    write_step(path, "Part name", [(x0, y0, z0, x1, y1, z1, (r, g, b)), ...])

Box corners are in FOOTPRINT coordinates (mm, +y DOWN as in the footprint editor, z up from the board); the y flip to the STEP
frame (+y up, which is what KiCad expects) is done here, so the model needs no offset or rotation in the footprint.
Colours 0..1.  Each box is its own solid (overlaps are fine for a visual / enclosure-envelope model).  Reads in KiCad 9 (OCC)."""


def write_step(path, name, boxes):
    L = []
    n = [0]

    def e(s):
        n[0] += 1
        L.append("#%d = %s;" % (n[0], s))
        return "#%d" % n[0]

    f = lambda v: ("%.6f" % (v + 0.0)).rstrip("0")      # STEP reals need the point: 3 -> "3.", -7.95 -> "-7.95"
    pt = lambda p: e("CARTESIAN_POINT('',(%s,%s,%s))" % tuple(f(c) for c in p))
    dr = lambda d: e("DIRECTION('',(%s,%s,%s))" % tuple(f(c) for c in d))
    app = e("APPLICATION_CONTEXT('core data for automotive mechanical design processes')")
    e("APPLICATION_PROTOCOL_DEFINITION('international standard','automotive_design',2000,%s)" % app)
    pc = e("PRODUCT_CONTEXT('',%s,'mechanical')" % app)
    prod = e("PRODUCT('%s','%s','',(%s))" % (name, name, pc))
    pdf = e("PRODUCT_DEFINITION_FORMATION('','',%s)" % prod)
    pdc = e("PRODUCT_DEFINITION_CONTEXT('part definition',%s,'design')" % app)
    pd = e("PRODUCT_DEFINITION('design','',%s,%s)" % (pdf, pdc))
    pds = e("PRODUCT_DEFINITION_SHAPE('','',%s)" % pd)
    lu = e("( LENGTH_UNIT() NAMED_UNIT(*) SI_UNIT(.MILLI.,.METRE.) )")
    au = e("( NAMED_UNIT(*) PLANE_ANGLE_UNIT() SI_UNIT($,.RADIAN.) )")
    su = e("( NAMED_UNIT(*) SI_UNIT($,.STERADIAN.) SOLID_ANGLE_UNIT() )")
    um = e("UNCERTAINTY_MEASURE_WITH_UNIT(LENGTH_MEASURE(1.E-07),%s,'distance_accuracy_value','confusion accuracy')" % lu)
    ctx = e("( GEOMETRIC_REPRESENTATION_CONTEXT(3) GLOBAL_UNCERTAINTY_ASSIGNED_CONTEXT((%s)) GLOBAL_UNIT_ASSIGNED_CONTEXT((%s,%s,%s)) "
            "REPRESENTATION_CONTEXT('Context #1','3D Context with UNIT and UNCERTAINTY') )" % (um, lu, au, su))
    origin = e("AXIS2_PLACEMENT_3D('',%s,%s,%s)" % (pt((0, 0, 0)), dr((0, 0, 1)), dr((1, 0, 0))))
    solids, styled = [], []
    # faces: (corner bits in loop order, outward normal); loops are counter-clockwise seen from outside
    FACES = [([(0, 0, 0), (0, 1, 0), (1, 1, 0), (1, 0, 0)], (0, 0, -1)),
             ([(0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)], (0, 0, 1)),
             ([(0, 0, 0), (0, 0, 1), (0, 1, 1), (0, 1, 0)], (-1, 0, 0)),
             ([(1, 0, 0), (1, 1, 0), (1, 1, 1), (1, 0, 1)], (1, 0, 0)),
             ([(0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)], (0, -1, 0)),
             ([(0, 1, 0), (0, 1, 1), (1, 1, 1), (1, 1, 0)], (0, 1, 0))]
    for (x0, y0, z0, x1, y1, z1, rgb) in boxes:
        y0, y1 = -max(y0, y1), -min(y0, y1)          # footprint y (down) -> STEP y (up)
        x0, x1, z0, z1 = min(x0, x1), max(x0, x1), min(z0, z1), max(z0, z1)
        P = lambda bits: (x1 if bits[0] else x0, y1 if bits[1] else y0, z1 if bits[2] else z0)
        vtx = {}
        for bx in (0, 1):
            for by in (0, 1):
                for bz in (0, 1):
                    vtx[(bx, by, bz)] = e("VERTEX_POINT('',%s)" % pt(P((bx, by, bz))))
        edges = {}

        def edge(a, b):
            key = (min(a, b), max(a, b))
            if key not in edges:
                pa, pb = P(key[0]), P(key[1])
                d = tuple(q - p for p, q in zip(pa, pb))
                ln = sum(c * c for c in d) ** 0.5
                line = e("LINE('',%s,%s)" % (pt(pa), e("VECTOR('',%s,%s)" % (dr(tuple(c / ln for c in d)), f(ln)))))
                edges[key] = e("EDGE_CURVE('',%s,%s,%s,.T.)" % (vtx[key[0]], vtx[key[1]], line))
            return edges[key], ".T." if a < b else ".F."
        faces = []
        for loop, nrm in FACES:
            oes = []
            for i in range(4):
                ec, sense = edge(loop[i], loop[(i + 1) % 4])
                oes.append(e("ORIENTED_EDGE('',*,*,%s,%s)" % (ec, sense)))
            bound = e("FACE_OUTER_BOUND('',%s,.T.)" % e("EDGE_LOOP('',(%s))" % ",".join(oes)))
            ref = (0, 0, 1) if nrm[2] == 0 else (1, 0, 0)
            plane = e("PLANE('',%s)" % e("AXIS2_PLACEMENT_3D('',%s,%s,%s)" % (pt(P(loop[0])), dr(nrm), dr(ref))))
            faces.append(e("ADVANCED_FACE('',(%s),%s,.T.)" % (bound, plane)))
        solid = e("MANIFOLD_SOLID_BREP('',%s)" % e("CLOSED_SHELL('',(%s))" % ",".join(faces)))
        solids.append(solid)
        col = e("COLOUR_RGB('',%s,%s,%s)" % tuple(f(c) for c in rgb))
        sss = e("SURFACE_STYLE_USAGE(.BOTH.,%s)" % e("SURFACE_SIDE_STYLE('',(%s))" % e(
            "SURFACE_STYLE_FILL_AREA(%s)" % e("FILL_AREA_STYLE('',(%s))" % e("FILL_AREA_STYLE_COLOUR('',%s)" % col)))))
        styled.append(e("STYLED_ITEM('color',(%s),%s)" % (e("PRESENTATION_STYLE_ASSIGNMENT((%s))" % sss), solid)))
    rep = e("ADVANCED_BREP_SHAPE_REPRESENTATION('',(%s,%s),%s)" % (origin, ",".join(solids), ctx))
    e("SHAPE_DEFINITION_REPRESENTATION(%s,%s)" % (pds, rep))
    e("MECHANICAL_DESIGN_GEOMETRIC_PRESENTATION_REPRESENTATION('',(%s),%s)" % (",".join(styled), ctx))
    head = ["ISO-10303-21;", "HEADER;", "FILE_DESCRIPTION(('%s'),'2;1');" % name,
            "FILE_NAME('%s','2026-01-01T00:00:00',(''),(''),'step_boxes.py','','');" % name,
            "FILE_SCHEMA(('AUTOMOTIVE_DESIGN { 1 0 10303 214 1 1 1 1 }'));", "ENDSEC;", "DATA;"]
    open(path, "w", encoding="ascii", newline="\n").write("\n".join(head + L + ["ENDSEC;", "END-ISO-10303-21;", ""]))
