import math
def cross(a,b):
    return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
def dot(a,b):return a[0]*b[0]+a[1]*b[1]+a[2]*b[2]
def unit(v):
    d=dot(v,v)
    return tuple(i/math.sqrt(d) for i in v) if d>1.e-10 and math.isfinite(d) else None
def arr(x):return [(v.x,v.y,v.z) for v in LU.convert_vector_list_to_array(x)]
def norms(m):return arr(NRM.get_mesh_per_vertex_normals(m,False)[1])
def frame(m):
    _,tx,ty,ok,gaps=NRM.get_mesh_per_vertex_tangents(m,False)
    if not ok:return None
    return arr(tx),arr(ty)
def projected(t,n):
    p=dot(t,n)
    return unit(tuple(t[i]-p*n[i] for i in range(3)))

def finish_frame(dm,rest,donor):
        NRM.compute_tangents(dm,u.GeometryScriptTangentsOptions())
        normals=norms(dm);active=frame(dm)
        if not active:raise RuntimeError('No tangent overlays')
        xs,ys=[],[]
        fallback=0
        for i,v in enumerate(normals):
            n=unit(v) or (unit(rest[i]) if i<len(rest) else None) or (0.,0.,1.)
            x=projected(active[0][i],n)
            yref=active[1][i]
            if x is None:
                fallback+=1
                if donor and i<len(donor[0]):x=projected(donor[0][i],n)
                if x is None:x=unit(cross((1.,0.,0.) if abs(n[0])<.8 else (0.,1.,0.),n))
                if donor and i<len(donor[0]):yref=donor[1][i]
            y=unit(cross(n,x))
            if abs(dot(y,yref))<.0001 and donor and i<len(donor[0]):yref=donor[1][i]
            if dot(y,yref)<0.:y=tuple(-a for a in y)
            xs.append(u.Vector(*x));ys.append(u.Vector(*y))
        NRM.set_mesh_per_vertex_tangents(dm,LU.convert_array_to_vector_list(xs),LU.convert_array_to_vector_list(ys))
        return fallback
