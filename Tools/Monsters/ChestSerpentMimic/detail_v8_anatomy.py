"""Centimetre-space anatomy, using the pre-panel V6 mesh underneath the V7 repairs."""
import math
from math import sin,cos,pi,tau,exp
from mathutils import Vector
import bmesh

def smooth(a,b,x):
    t=max(0,min(1,(x-a)/(b-a)))
    return t*t*(3-2*t)

def pow_signed(x,p):
    return math.copysign(abs(x)**p,x)

def weights(a,b,s):
    return {a:1-s,b:s}

class Sculpt:
    def __init__(self,obj):
        self.obj=obj
        self.bm=bmesh.new()
        self.bm.from_mesh(obj.data)
        self.uv=self.bm.loops.layers.uv.active
        self.dw=self.bm.verts.layers.deform.active
        self.groups={vg.name:vg.index for vg in obj.vertex_groups}
        self.new=[]
        self.inner=[]

    def vert(self,p,w):
        v=self.bm.verts.new(p)
        for name,value in w.items():
            if value>0: v[self.dw][self.groups[name]]=value
        return v

    def face(self,verts,uvs,mat):
        f=self.bm.faces.new(verts)
        f.material_index=mat
        f.smooth=True
        for l,t in zip(f.loops,uvs):l[self.uv].uv=t
        self.new.append(f)
        return f

    def band(self,r1,r2,v1,v2,mat,u0,u1):
        count=len(r1)
        for j in range(count):
            k=(j+1)%count
            a=u0+(u1-u0)*j/count
            b=u0+(u1-u0)*(j+1)/count
            self.face([r1[j],r1[k],r2[k],r2[j]],[(a,v1),(b,v1),(b,v2),(a,v2)],mat)

    def cap(self,ring,p,w,v0,v1,mat,u0,u1):
        pole=self.vert(p,w)
        for j in range(len(ring)):
            a=u0+(u1-u0)*j/len(ring)
            b=u0+(u1-u0)*(j+1)/len(ring)
            self.face([ring[j],ring[(j+1)%len(ring)],pole],[(a,v0),(b,v0),((a+b)*.5,v1)],mat)

    def strip_old(self):
        # The original colour-based selection included gingiva and missed parts of the fork.
        # Use separate floor heights behind the teeth, at the gum and beyond the front lip.
        bm=self.bm
        indices={self.groups[f'tongue_{j:02}'] for j in range(1,5)}
        remove=set()
        for v in bm.verts:
            x,y,z=v.co
            d=-y
            if not v.link_faces:continue
            mat=v.link_faces[0].material_index
            if mat==0:
                bottom=135.7 if d<70 else 137.45 if d<85.5 else 140.55 if d<92 else 137.6
                width=13 if d<85.5 else 8.4 if d<96 else 16.7
                if 57<d<126 and abs(x)<width and bottom<z<(154.5 if d<96 else 161):
                    remove.add(v)
                elif indices.intersection(v[self.dw].keys()):
                    v[self.dw].clear()
                    v[self.dw][self.groups['chest_lid' if z>154 else 'chest_lower']]=1.
        # The old recessed funnel runs into the wooden planks. Retain the separate floor and roof.
        stack=[v for v in bm.verts if v.link_faces and v.link_faces[0].material_index==2 and v.co.y>-39]
        while stack:
            v=stack.pop()
            if v in remove:continue
            remove.add(v)
            stack.extend(ed.other_vert(v) for ed in v.link_edges)
        bmesh.ops.delete(bm,geom=list(remove),context='VERTS')
        for f in bm.faces:
            if f.material_index==2:
                for l in f.loops:
                    l[self.uv].uv.x=.012+.63*l[self.uv].uv.x

    def tube(self,points,radii,skin,mat=3,radial=10,span=(.06,.84),phase=0):
        pts=list(map(Vector,points))
        normal=Vector((1,0,0))
        u0,u1=(.02,.64) if mat==2 else (.01,.99)
        for i,p in enumerate(pts):
            t=i/(len(pts)-1)
            axis=(pts[min(i+1,len(pts)-1)]-pts[max(0,i-1)]).normalized()
            if abs(axis.dot(normal))>.95: normal=axis.orthogonal()
            normal=(normal-axis*normal.dot(axis)).normalized()
            side=axis.cross(normal)
            ring=[]
            for k in range(radial):
                a=tau*k/radial
                r=radii[i]*(1+.054*sin(3*a+4*t+phase)+.035*cos(5*a-8*t))
                q=p+r*(normal*cos(a)+side*sin(a))
                ring.append(self.vert(q,skin(q)))
            v=span[0]+(span[1]-span[0])*t
            if i==0:
                q=p-axis*radii[i]*.63
                self.cap(ring,q,skin(q),v,v-.012,mat,u0,u1)
            else:self.band(last,ring,prev,v,mat,u0,u1)
            last,prev=ring,v
        q=p+axis*radii[-1]*.84
        self.cap(ring,q,skin(q),v,v+.012,mat,u0,u1)

    def pharynx(self):
        def hinge(p):return weights('chest_lower','chest_lid',smooth(144,158,p[2]))
        start=len(self.new)
        # Superelliptical rim disappears underneath the side gums. Vary depth and fold termination.
        for i in range(23):
            t=i/22
            ring=[]
            for j in range(72):
                a=tau*j/72
                theta=a+.095*t*sin(3*a+2.5*t)+.1*t
                lateral=pow_signed(cos(theta),.59+.4*t)
                vertical=pow_signed(sin(theta),.68+.32*t)
                fold=(.5+.5*cos(13*a+.82*sin(5*a+3*t)+1.4*sin(2*a-1.6*t)))**2
                fold*=sin(pi*t)**.78*(.8+.33*sin(7*a+4*t))
                rad=(1-.955*t)*(1-.074*fold+.038*t*cos(3*a+.5))
                x=41*rad*lateral-2.8*t
                z=150+2*t+(17.3 if vertical>0 else 15.4)*rad*vertical
                y=-62.4+9.4*(t**.84)-1.8*fold+sin(pi*t)*(.74*cos(3*a)+.42*sin(8*a+2*t))
                y+=3.3*abs(lateral)**5*(1-t)**2
                ring.append(self.vert((x,y,z),hinge((x,y,z))))
            v=.25+.69*t
            if i:self.band(last,ring,prev,v,2,.012,.645)
            last,prev=ring,v
        self.cap(ring,(-2.8,-52.7,152),hinge((0,0,152)),prev,.977,2,.012,.645)
        self.inner=self.new[start:]
        # A fleshy channel shields the root while the mobile shaft slides between the inner ridges.
        lower=lambda p:{'chest_lower':1.}
        for sign in (-1,1):
            points=[];radii=[]
            for i in range(15):
                t=i/14
                points.append((sign*(8.8+2.9*sin(pi*t)-2.2*t),-54.7-32*t,141.7+2.6*sin(pi*(t+.12))-4*t))
                radii.append(1.3+3.9*(1-t)**.9+.32*sin(12*t))
            self.tube(points,radii,lower,2,14,(.39,.085))
            # Palatoglossal arches embedded at both ends
            for k in range(2):
                pts=[];rs=[]
                for j in range(17):
                    t=j/16
                    pts.append((sign*(13+4*k+(14+2*k)*sin(pi*t)+4*t),-56.4-(5.8+.65*k)*sin(pi*t),139+23*t+.8*sin(7*t+sign)))
                    rs.append(.42+(1.74-.48*k)*sin(pi*t)**.7)
                self.tube(pts,rs,hinge,2,10,(.24,.47),sign*k)
        self.tube([(0,-53,139),(0,-61,139),(0,-70,139),(0,-80,138),(0,-87,137)],
                  [4.1,5.,4.2,3.2,1.65],lower,2,16,(.37,.12))

    def tongue(self):
        # A single manifold Y. At the split the two half-rings share a vertical septum.
        # No moving vertex is weighted to the teeth or the stationary palate.
        def skin(d):
            w=[1-smooth(65,84,d),smooth(65,84,d)*(1-smooth(84,102,d)),
               smooth(84,102,d)*(1-smooth(102,116,d)),smooth(102,116,d)]
            return {f'tongue_{i+1:02}':a for i,a in enumerate(w)}
        for i in range(37):
            t=i/36
            d=49+56*t
            rx=9.7-4.75*t+.85*sin(pi*t)
            rz=4.45-2.26*t+.46*sin(pi*t)
            x=.52*sin(t*tau)-.32*t
            z=145.2+2.7*sin(pi*t)+2.65*t-.85*sin(3*pi*t)
            ring=[]
            for j in range(32):
                a=pi/2+tau*j/32
                groove=exp(-((cos(a)/.19)**2))*max(0,sin(a))
                p=(x+rx*cos(a),-d,z+rz*sin(a)-(.28+.5*t)*groove+.14*sin(3*a+5*t))
                ring.append(self.vert(p,skin(d)))
            v=.03+.575*t
            if i:self.band(last,ring,prev,v,2,.691,.989)
            else:self.cap(ring,(0,-47.4,145.3),skin(49),v,.012,2,.691,.989)
            last,prev=ring,v
        seam=[]
        for j in range(1,5):
            p=ring[0].co.lerp(ring[16].co,j/5)
            p.y-=1.3*sin(j*pi/5)
            seam.append(self.vert(p,skin(105)))
        for sign in (-1,1):
            last=(ring[:17]+seam[::-1]) if sign<0 else (ring[16:]+[ring[0]]+seam)
            prev=.605
            n=len(last)
            for i in range(1,20):
                t=i/19
                d=105+(26-1.3*sign)*t
                taper=1-.955*t**1.32
                xc=x+sign*(2.55+7.9*t+1.3*sin(1.24*pi*t))+.76*sin(4.2*t)
                zc=z+4.2*sin(pi*.78*t)+2.95*t+sign*1.24*sin(3.6*t)
                seg=[]
                for j in range(n):
                    a=(pi/2 if sign<0 else 1.5*pi)+tau*j/n
                    # Bias the first part of the section toward the two half-ellipses.
                    a-=.78*sin(pi*j/n)
                    q=Vector((xc+2.83*taper*cos(a),-d,zc+1.92*taper*sin(a)))
                    if i<5:
                        p=(ring[:17]+seam[::-1] if sign<0 else ring[16:]+[ring[0]]+seam)[j].co.copy()
                        p.y-=d-105
                        q=p.lerp(q,smooth(0,5,i))
                    seg.append(self.vert(q,skin(d)))
                v=.605+.366*t
                self.band(last,seg,prev,v,2,.691,.989)
                last,prev=seg,v
            self.cap(last,(xc,-d-.34,zc-.05),skin(d),prev,.985,2,.691,.989)

    def collar(self):
        # A buried ellipsoidal sleeve between the underside of the chest and the neck.
        # Surround it with tendons that turn over the joint and branch beneath the old chains.
        def skin(p):
            x,y,z=p
            n=smooth(-41,2,y)
            low=smooth(116,89,z)
            return {'chest_lower':1-n*.75,'neck_05':n*(.63-.44*low),'neck_04':n*(.12+.44*low)}
        def surface(t,a,offset=0):
            w=sin(pi*t)**.45
            center=Vector((4.4*t,-49+61*t,120-18*t+3.4*sin(pi*t)))
            mass=1+.056*sin(5*a+3*t)+.032*cos(9*a-4*t)+.022*sin(14*t+2*a)
            return center+Vector(((25.6*w*mass+offset)*cos(a),2.3*sin(a)*w,
                                  (18.2*w*mass+offset)*sin(a)))
        for i in range(1,34):
            t=i/34
            ring=[]
            for j in range(44):
                a=tau*j/44
                p=surface(t,a)
                ring.append(self.vert(p,skin(p)))
            v=.025+.95*t
            if i==1:
                p=surface(0,0)
                self.cap(ring,p,skin(p),v,.015,3,0,1)
            else:self.band(last,ring,prev,v,3,0,1)
            last,prev=ring,v
        p=surface(1,0)
        self.cap(last,p,skin(p),prev,.989,3,0,1)
        for side in (-1,1):
            for k,(a0,a1,bend,girth) in enumerate([(.82,.38,.22,2.9),(.58,-.2,.06,2.36),(.11,-.86,-.17,3.1),(-.53,-1.25,-.15,1.78)]):
                def track(q,branch=0):
                    t=.105+q*(.755+.062*cos(k*4+side))
                    a=a0+(a1-a0)*q+bend*sin(pi*q)+.09*sin(9*q+side+k)+.068*side+branch
                    if side<0:a=pi-a
                    return surface(t,a,-4.6+5.05*sin(pi*q)**.47)
                pts=[];rs=[]
                for j in range(24):
                    q=j/23
                    pts.append(track(q))
                    rs.append(.28+girth*sin(pi*q)**.62*(1+.16*cos(15*q+k+side)-.22*q))
                self.tube(pts,rs,skin,3,11,(.04,.88),k)
                if k==3:continue
                # Oblique secondary fibres, branching at different distances on each side.
                pts=[];rs=[]
                for j in range(13):
                    q=j/12
                    p=track(.29+.06*sin(side+k)+.55*q,(.43 if k%2 else -.37)*q**1.22)
                    p.x-=side*3.6*q**4
                    pts.append(p);rs.append(1.14-.89*q+.16*sin(7*q))
                self.tube(pts,rs,skin,3,8,(.22,.94),side)

    def finish(self):
        bm=self.bm
        bmesh.ops.recalc_face_normals(bm,faces=self.new)
        # The pharynx is an inward facing bowl, viewed down world +Y.
        bm.normal_update()
        if sum(f.normal.y*f.calc_area() for f in self.inner)>0:
            bmesh.ops.reverse_faces(bm,faces=self.inner)
        bm.normal_update()
        bm.to_mesh(self.obj.data)
        bm.free()
        self.obj.data.update()

def rebuild(obj):
    sc=Sculpt(obj)
    sc.strip_old()
    sc.pharynx()
    sc.tongue()
    sc.collar()
    sc.finish()
