"""Reuse the original physical interfaces, material UVs and anchor points of the R25 editable masters."""
import sys,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from jeweller import *
import architecture
root=base.parent/'ApartmentR25_20261226'
library={'Club':'StrengthAndEndurance','Brackets':'RackBearingCovers','GymRevision':'WeightIndex','Decor':'ObjectsInUse','Final':'CloseDetails','Tailored':'FoldStudy'}
def bring(folder,names,skip=lambda key,mat,v:False,alter=lambda key,mat,v:v):
    original=root/(folder+'Source')/(library[folder]+'.blend')
    with bpy.data.libraries.load(str(original),link=False) as (src,dst):dst.objects=list(names)
    for obj in dst.objects:
        key=obj.name;m=obj.data;start(key)
        roles=[mat.name.split('.')[0]for mat in m.materials]
        uv=m.uv_layers[0].data
        pts=[Vector((v.co.x*100,-v.co.y*100,v.co.z*100))for v in m.vertices]
        for f in m.polygons:
            tag=roles[f.material_index]
            tri=[pts[m.loops[i].vertex_index]for i in f.loop_indices][::-1]
            center=(tri[0]+tri[1]+tri[2])/3.
            if skip(key,tag,center):continue
            outpts=[alter(key,tag,v) for v in tri]
            face(outpts,tag,f.use_smooth,[uv[i].uv[:]for i in f.loop_indices][::-1])
        bpy.data.objects.remove(obj,do_unlink=True)
def quilt(x,y,z,w,d,seed,m='OchreLeather',R=3.,rise=1.55,compact=False):
    from welt import stitch as stitch_thread
    # Upper skin references the original top of the seat. A shallow central dish and crimped piping
    # follow expected pressure locations while maintaining the same gameplay seat and collision.
    sx=[0.,.012,.029,.058,.098,.145,.2,.28,.35,.43,.50,.57,.65,.72,.8,.855,.902,.942,.971,.988,1.]
    sy=sorted(set(sx+([.076+i/19. for i in range(17)] if compact else [.07+i/32. for i in range(28)])))
    def pt(t,s):
        a=(t-.5)*2;b=(s-.5)*2
        u=a*(w*.5+.58);v=b*(d*.5+.59)
        q=max(0.,abs(v)-(d*.5-R))
        bend=R+.59-sqrt(max(.0,(R+.59)**2-q*q))
        u-=a*bend
        deltaX=(1.-abs(a))*w*.5;deltaY=(1.-abs(b))*d*.5
        delta=min(deltaX,deltaY)
        pressure=(.71*exp(-((u-.6)/10.)**2-((v+d*.21)/(d*.241))**2)+.46*exp(-((u+2.3)/10.)**2-((v-d*.264)/(d*.214))**2))
        side=(.143*sin(.84*v+u*.33+seed)+.069*sin(1.65*v-u*.35+seed))
        pucker=side*exp(-deltaX*.216)+.107*sin(u*1.18+seed+.24*v)*exp(-deltaY*.44)
        dip=exp(-((deltaX-3.67)/.76)**2)*.274
        depress=.75*pressure*rise
        h=z+.127+rise-depress-.49*rise*exp(-delta*.15)-dip+pucker
        h-=2.61*exp(-delta*.987)+.51*exp(-delta*.31)
        return (x+u-.58*a*exp(-delta*.975),y+v-.62*b*exp(-delta*.975),h)
    for j in range(len(sy)-1):
        for k in range(len(sx)-1):
            S=[(sx[k],sy[j]),(sx[k+1],sy[j]),(sx[k+1],sy[j+1]),(sx[k],sy[j+1])]
            face([pt(a,b) for a,b in S],m if k not in (1,18) or m=='Leather' else 'Seat',True,[(a*w*.01,b*d*.01)for a,b in S])
    looppts=[pt(i,0.)for i in sx[:-1]]+[pt(1.,j) for j in sy[:-1]]+[pt(i,1.) for i in sx[::-1][:-1]]+[pt(0.,j) for j in sy[::-1][:-1]]
    prev=looppts
    for j,(scale,dz) in enumerate([(1.009,-2.82),(1.021,-3.34),(1.022,-4.03),(1.022,-4.38),(1.02,-4.66),(1.024,-4.94),(1.019,-5.45),(1.015,-6.69),(.99,-8.24)]):
        row=[(x+(a-x)*scale,y+(b-y)*scale,z+dz+.074*sin(b*.514+seed+dz)) for a,b,h in looppts]
        for i in range(len(prev)):
            face([row[i-1],row[i],prev[i],prev[i-1]],'Harness' if j==4 else m,True)
        if j==5:sweep(row,.118,'Trim',4 if compact else 6,True)
        if j==6:
            for a,b in zip(row,row[1:]):
                p,q=Vector(a),Vector(b);n=int((q-p).length/.96)
                if n<1:continue
                for stitch in range(n):
                    s=p.lerp(q,stitch/n);end=p.lerp(q,(stitch+.54)/n)
                    bias=Vector((s.x-x,s.y-y,0.)).normalized()*.093
                    if compact:stitch_thread(s+bias,end+bias,bias)
                    else:beam(s+bias,end+bias,.067,.063,'Stitch',0)
        prev=row
    for r in [.098,.902]:
        path=[Vector(pt(r,s))+Vector((0,0,.013))for s in sy[3:-3]]
        sweep(path,.068,'Saddle',4 if compact else 5)
        for i,(a,b) in enumerate(zip(path,path[1:])):
            if (a-b).length<.42:continue
            diff=Vector((.19 if r<.5 else -.19,0,.094))
            if compact:stitch_thread(a+diff,a.lerp(b,.58)+diff,(0,0,1),.113)
            else:beam(a+diff,a.lerp(b,.58)+diff,.091,.081,'Stitch',0)
def terry(x,y,z,w,d,h,m,phase):
    # Cross sections at the pinched hem, then across the two returning layers.
    n=25
    rings=[]
    for j in range(n):
        u=j/(n-1.)
        a=u-.5
        edge=min(u,1.-u)
        w0=w*(.952+.048*min(1,edge*13))
        Y=y+d*a
        def P(side,t):
            b=sin(12*u+phase)
            c=sin(side*4.6+phase+.9*b+8.76*u)
            return (x+side*w0*.5+.28*b+.31*c, Y+.32*sin(.7*phase+side*4.68+t), z+h*t+.19*c+.092*sin(4*u+side*13.3)+.122*b*t)
        section=[(-.954,.04),(-.994,.15),(-1,.37),(-.984,.48),(-1,.591),(-.993,.783),(-.941,.941)]
        section+=[(i/8,1.-.11*exp(-((abs(i/8)-.763)/.076)**2)) for i in range(-7,8)]
        section+=[(.928,.942),(.994,.795),(1.,.584),(.968,.48),(.996,.34),(.989,.173),(.949,.044)]
        rings.append([P(a,b)for a,b in section])
    for j,(a,b) in enumerate(zip(rings,rings[1:])):
        for i in range(len(a)):
            face([a[i-1],a[i],b[i],b[i-1]],'Indigo' if i in (9,20) else m,True)
    for ring,side in [(rings[0],-1),(rings[-1],1)]:
        p=Vector((x,ring[0][1]+side*.24,z+h*.462))
        end=[Vector(v).lerp(p,.139)+Vector((0,.34*side,0)) for v in ring]
        for i in range(len(ring)):
            f=[ring[i-1],ring[i],end[i],end[i-1]]
            face(f[::-1] if side==-1 else f,m,True)
        face(end if side==1 else end[::-1],m)
        sweep([(x+w*i/20,y+side*(d*.5+.61),z+h*.48+.1*sin(i*.84))for i in range(-9,10)],.076,'Seam',5)
