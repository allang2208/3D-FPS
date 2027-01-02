# Angular matching functions for R4, R5 and Compact V5. Executed with the active mesh bindings.
def boundary_ring(z):
    edges=[e for e in bm.edges if e.is_boundary and all(abs(v.co.z-z)<2e-6 for v in e.verts)]
    points=set(v for e in edges for v in e.verts)
    if not points:raise RuntimeError('Missing mating loop at '+str(z))
    center=Vector(((min(v.co.x for v in points)+max(v.co.x for v in points))/2,
                   (min(v.co.y for v in points)+max(v.co.y for v in points))/2,z))
    ordered=sorted((math.atan2(v.co.y-center.y,v.co.x-center.x)%(2*math.pi),v) for v in points)
    return center,ordered

def split_ring(center,ordered):
    output={round(a,10):v for a,v in ordered}
    for index,(a,start) in enumerate(ordered):
        b,end=ordered[(index+1)%len(ordered)]
        if b<=a:b+=2*math.pi
        targets=sorted(t if t>a else t+2*math.pi for t in angles if a+1e-8<(t if t>a else t+2*math.pi)<b-1e-8)
        original=start.co.copy();edge_vector=end.co-original;current=start
        for t in targets:
            ray=Vector((math.cos(t),math.sin(t),0));aa=original-center
            cross=lambda p,q:p.x*q.y-p.y*q.x
            radius=cross(aa,edge_vector)/cross(ray,edge_vector)
            pos=center+ray*radius
            edge=next((e for e in current.link_edges if end in e.verts),None)
            if edge is None:
                raise RuntimeError('Mating boundary is disconnected')
            fraction=(pos-current.co).length/(end.co-current.co).length
            _,new=bmesh.utils.edge_split(edge,current,max(0,min(1,fraction)));new.co=pos
            output[round(t%(2*math.pi),10)]=new;current=new
    return [output[min(output,key=lambda key:abs((key-a+math.pi)%(2*math.pi)-math.pi))] for a in angles]
