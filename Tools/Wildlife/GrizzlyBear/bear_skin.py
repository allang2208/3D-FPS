"""R2 grizzly bind-space profile and anatomical weights, Blender NumPy only."""
import numpy as np


def ramp(x,a,b):
    t=np.clip((x-a)/(b-a),0,1)
    return t*t*(3-2*t)


def shape(v):
    """Flatten the sharp crest into the shoulder mass without shaving off the fur."""
    x,h,z=v.T
    upper=ramp(h,1.04,1.423)
    crest=np.exp(-.5*((z-.251)/.173)**2)
    center=np.exp(-.5*((z+.255)/.205)**2)
    top=ramp(h, .92,1.243)
    output=v.copy()
    output[:,1] += -.058*upper*crest + .029*center*top
    output[:,0] += .052*x*crest*ramp(h,.94,1.335)
    return output


def distribute(v,weights,bind):
    """Continuous bind-space fields around the spine, shoulder, hip and four limbs.

    Never assign limbs by a hard split along X or Z. The belly spans both axes.
    Outside the legs and withers, retain original head, ears and tail detail.
    """
    x,h,z=v.T
    result=np.zeros_like(weights)
    load=np.zeros(len(v),dtype='f')
    for i,(a,b,c,d,e) in enumerate(((14,13,12,11,10),(19,18,17,16,15),
                                    (4,3,2,1,0),(9,8,7,6,5))):
        side=1 if i%2==0 else -1
        fore=i<2
        wrist=bind[c,1,3]
        hinge=bind[b,1,3]
        calf=ramp(h,max(.081,wrist-.047),wrist+.073)
        upper=ramp(h,hinge-.143,hinge+.125)
        toe=ramp(z,bind[d,2,3]+.018,bind[d,2,3]+.113)
        heel=ramp(h,.033,wrist+.019)
        # Where the columns of the legs meet the trunk, their horizontal field
        # gradually widens medially and rolls off inside the armpit and groin.
        rise=ramp(h,.29,.695)
        radius=.05+rise*(.208 if fore else .166)
        lateral=ramp(side*x,0,radius)
        dz=np.abs(z-(.312 if fore else -.706))
        length=(1-ramp(dz,.14,.515 if fore else .46))
        # The front claws extend 26.6 cm beyond the column centre. Keep the
        # tips inside the full-weight region, with a margin for the decimator.
        low=1-ramp(dz,.302,.417)
        mass=lateral*((1-rise)*low+rise*length)*(1-ramp(h,.462,1.084))
        result[:,a]=mass*upper
        result[:,b]=mass*(1-upper)*calf
        result[:,c]=mass*(1-calf)*heel
        result[:,d]=mass*(1-calf)*(1-heel)*(1-toe)
        result[:,e]=mass*(1-calf)*(1-heel)*toe
        load+=mass
    # The original central spine chain has equal motion across adjacent links.
    # Use the adjacent thoracic link at the withers and blend the neck in slowly.
    neck=ramp(z,.153,.68)
    thoracic=ramp(z,-.16,.27)
    result[:,32]=(1-load)*neck
    result[:,34]=(1-load)*(1-neck)*thoracic
    result[:,35]=(1-load)*(1-neck)*(1-thoracic)
    preserve=np.maximum(ramp(z,.505,.738)*ramp(h,.65,.92),
                        ramp(-z,.88,1.10)*ramp(h,.53,.76))
    weights[:]=result*(1-preserve[:,None])+weights*preserve[:,None]
    ids=np.argpartition(weights,-4,axis=1)[:,-4:]
    w=np.take_along_axis(weights,ids,axis=1)
    w/=np.maximum(w.sum(axis=1,keepdims=True),1e-8)
    return ids,w


def apply(mesh,bind,*,distal_only=False):
    import bmesh
    co=np.empty((len(mesh.vertices),3),'f')
    mesh.vertices.foreach_get('co',co.ravel())
    v=co[:,[0,2,1]]*np.array([.01,.01,-.01],'f')
    weights=np.zeros((len(v),41),dtype='f')
    for vert in mesh.vertices:
        for group in vert.groups:
            weights[vert.index,group.group]=group.weight
    ids,w=distribute(v,weights,bind)
    if not distal_only:
        co=shape(v)[:,[0,2,1]]*np.array([100,-100,100],'f')
        mesh.vertices.foreach_set('co',co.ravel())
    bm=bmesh.new()
    bm.from_mesh(mesh)
    layer=bm.verts.layers.deform.verify()
    for vert in bm.verts:
        if distal_only and v[vert.index,1]>.26:
            continue
        group=vert[layer]
        group.clear()
        for i,weight in zip(ids[vert.index],w[vert.index]):
            if weight>1e-6:
                group[int(i)]=float(weight)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
