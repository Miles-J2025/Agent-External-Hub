"""Neutral centreline swept solids for the STEP and graphical review.
These are installation corridors; branches intentionally connect at a common ferrule.
"""
import numpy as np
import cadquery as cq
from routes import routes


def envelope(line):
    pts=line.xyz
    start=cq.Vector(*pts[0])
    if len(pts)==2:
        d=pts[1]-pts[0]
        return cq.Solid.makeCylinder(line.radius,float(np.linalg.norm(d)),start,cq.Vector(*d))
    if line.joint in ('P','R'):
        edge=cq.Edge.makeThreePointArc(start,cq.Vector(*pts[len(pts)//2]),cq.Vector(*pts[-1]))
    elif line.joint=='Y':
        # 1.5 turns and 36 axial travel, exact neutral helix.
        center=tuple(pts[0]-[51,0,0])
        edge=cq.Wire.makeHelix(24,36,51,center=center)
    else:
        # rounded() stores one linear chord between uniform circular samples.
        # Recover lines and tangent arcs exactly. Spline fits can oscillate on the straights.
        spans=np.linalg.norm(np.diff(pts,axis=0),axis=1)
        edges=[]
        i=0
        while i<len(pts)-1:
            edges.append(cq.Edge.makeLine(tuple(pts[i]),tuple(pts[i+1])))
            i+=1
            if i==len(pts)-1: break
            j=i+1
            while j<len(spans) and abs(spans[j]-spans[i])<1e-7:
                j+=1
            assert j-i>=5,(line.key,i,j,spans)
            edges.append(cq.Edge.makeThreePointArc(tuple(pts[i]),tuple(pts[(i+j)//2]),tuple(pts[j])))
            i=j
        edge=cq.Wire.assembleEdges(edges)
    path=cq.Workplane(obj=edge)
    section=cq.Plane(origin=start,normal=edge.tangentAt(0))
    s=cq.Workplane(section).circle(line.radius).sweep(path,isFrenet=False).val()
    assert s.isValid() and len(s.Solids())==1,line.key
    return s


def loom(m):
    for line in routes(m.p,m.axes):
        yield line,envelope(line)
