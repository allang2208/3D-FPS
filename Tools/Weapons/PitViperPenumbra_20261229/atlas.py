"""DEB-01: authored projection sheets, paint-transfer raster and phase-locked tangent relief."""
import numpy as np
import bpy,struct,json
from math import floor

S=4096
P=12
# x, y, width, height, projected horizontal origin, vertical origin and extents.
# Front/back marks get separate charts. Livery fields share the exact Y coordinate across bevels.
areas={
 'slide+':(0,0,4096,600,-151.,9.,214.,31.),
 'slide-':(0,600,4096,600,-151.,9.,214.,31.),
 'spine':(0,1200,4096,416,-151.,-13.,214.,26.),
 'base+':(0,1616,4096,454,-177.,-6.,269.,31.),
 'base-':(0,2070,4096,454,-177.,-6.,269.,31.),
 'frame':(0,2524,2048,348,-177.,-115.,269.,145.),
 'lands':(2048,2524,2048,348,-177.,-12.,269.,37.),
 'contact':(0,2872,1456,1224,4.,-94.,74.,68.),
 'lens':(1456,2872,592,352,24.,18.,24.,14.),
 'sole':(1456,3224,592,400,-177.,-14.,269.,28.),
 'return':(1456,3624,592,472,-177.,-19.,269.,38.)
}
# Local UV patches in the unused end of the existing atlas. Normalized to the
# R4 control instead of stretching a single small swatch across the whole prop.
detail={
 'padface':((2048,3648,704,448,40.,-12.,30.,27.),'DEB / Graphite grain'),
 'sideface':((2752,3648,832,448,28.,1.,30.,14.),'DEB / Carbon veil'),
 'topface':((3584,3648,512,448,28.,10.,30.,8.),'DEB / Brushed crest')
}
def basename(m):return m.split('  ')[0].strip()
def planar(tag,u,v):
    x,y,w,h,a,b,du,dv=detail[tag][0] if tag in detail else areas[tag]
    return ((x+P+(w-2*P)*min(1.,max(0.,(u-a)/du)))/S,(y+P+(h-2*P)*min(1.,max(0.,(v-b)/dv)))/S)
def field(m,normal,c,k):
    if m=='DEB / Graphite grain' and abs(normal.x)>.75:return 'padface'
    if m=='DEB / Carbon veil' and abs(normal.x)>.66:return 'sideface'
    if m=='DEB / Brushed crest' and normal.z>.28:return 'topface'
    if k.startswith('SM_PitViper'):return 'contact'
    if m.startswith('Polarized'):return 'lens'
    if m.startswith('Porcelain'):
        if abs(normal.x)>.63:return 'slide+' if c.x>=0 else 'slide-'
        return 'spine'
    if m.startswith('Limestone'):
        if abs(normal.x)>.96 and abs(c.x)>11.72 and -3.4<c.z<19.42:
            return 'base+' if c.x>=0 else 'base-'
        if c.z>-3 and abs(normal.z)>.75:return 'return'
        return 'frame'
    if m.startswith('Spine'):return 'sole' if abs(normal.z)>.88 else 'lands'
    return ''
def coord(name,tag,p,n,palette):
    x,y,z=p
    if tag:
        if tag=='topface':u,v=y,abs(x)
        elif tag in ('spine','sole','return'):u,v=y,x
        else:u,v=y,z
        # Give end-facing triangles and the contact panel edges valid tangent bases.
        if abs(n.y)>.78:u+=(x if tag not in ('spine','return','sole') else z-24)*.008
        if tag=='contact' and abs(n.z)>.77:v+=x*.016
        if tag=='frame' and abs(n.z)>.74:v+=x*.015
        return planar(tag,u,v)
    i=palette[name]
    if abs(n.x)>=max(abs(n.y),abs(n.z)):u,v=(y+180)/276,(z+118)/172
    elif abs(n.y)>abs(n.z):u,v=(x+24)/48,(z+118)/172
    else:u,v=(y+180)/276,(x+24)/48
    return ((2048+i%8*256+10+236*u)/S,(2872+i//8*152+10+132*v)/S)

def stamps(objects):
    # Use the authored outlined glyph faces (including counters), never a replacement typeface.
    groups={};dep=bpy.context.evaluated_depsgraph_get()
    for ob in objects:
        ev=ob.evaluated_get(dep);me=ev.to_mesh();me.transform(ob.matrix_world);me.update()
        x=sum(v.co.x for v in me.vertices)/len(me.vertices)
        sign=1 if x>0 else -1
        tag=('base' if ob['joint']=='WPN_root' else 'slide')+('+' if sign>0 else '-')
        a,b,w,h,u0,v0,du,dv=areas[tag]
        pts=np.array([(v.co.y,v.co.z) for v in me.vertices])
        pts=(pts-[u0,v0])*[(w-2*P)/du,(h-2*P)/dv]+P
        for t in me.loop_triangles:
            if t.normal.x*sign<.94:continue
            name=me.materials[t.material_index].name
            groups.setdefault(tag,{}).setdefault(name,[]).append(pts[list(t.vertices)])
        ev.to_mesh_clear()
    return groups

def coverage(tris,w,h):
    # 2x subpixels per axis and coverage union across the whole glyph.
    canvas=np.zeros((2*h,2*w),np.uint8)
    for tri in tris:
        a,b,c=tri*2-.5
        x0=max(0,int(np.ceil(min(a[0],b[0],c[0]))));x1=min(w*2,int(max(a[0],b[0],c[0]))+1)
        y0=max(0,int(np.ceil(min(a[1],b[1],c[1]))));y1=min(h*2,int(max(a[1],b[1],c[1]))+1)
        if x0>=x1 or y0>=y1:continue
        x=np.arange(x0,x1)[None,:];y=np.arange(y0,y1)[:,None]
        ok=True
        if (b[0]-a[0])*(c[1]-a[1])<(b[1]-a[1])*(c[0]-a[0]):c,b=b,c
        for i,j in ((a,b),(b,c),(c,a)):
            ok=ok & ((x-i[0])*(j[1]-i[1])<=(y-i[1])*(j[0]-i[0])+1e-7)
        canvas[y0:y1,x0:x1][ok]=1
    return canvas.reshape(h,2,w,2).mean((1,3),dtype=np.float32)

def inner(x,y,loop):
    flag=np.zeros(np.broadcast_shapes(x.shape,y.shape),bool)
    for (a,b),(c,d) in zip(loop,loop[1:]+loop[:1]):
        if b!=d:flag^=((y>b)!=(y>d)) & (x<a+(y-b)*(c-a)/(d-b))
    return flag

def make(root,art,panels):
    out=root/'Textures';out.mkdir(exist_ok=True,parents=True)
    grid=np.zeros((S,S,9),dtype=np.uint8);grid[:,:,6:]=(128,128,255)
    rng=np.random.default_rng(201102)
    mats={m.name:(list(m.diffuse_color[:3]),m.roughness,m.metallic) for m in bpy.data.materials if m.users and m.name!='Dots Stroke'}
    palette={k:i for i,k in enumerate(sorted(mats))}
    def find(prefix):return next(k for k in mats if k.startswith(prefix))
    decals=stamps(art)
    def paint(tag,name,x,y,w,h,a,b,du,dv):
        base,rough,metal=mats[name]
        color=np.empty((h,w,3),np.float32);color[:]=base
        height=np.zeros((h,w),np.float32);ao=np.ones_like(height)
        q=np.full_like(height,rough);met=np.full_like(height,metal)
        U=(np.arange(w,dtype='f')[None,:]+.5-P)/(w-2*P)
        V=(np.arange(h,dtype='f')[:,None]+.5-P)/(h-2*P)
        Y=a+du*U;Z=b+dv*V
        noise=rng.standard_normal((h,w),dtype='f')
        brush=rng.standard_normal((h,1),dtype='f')
        if tag.startswith(('slide','base')) or tag in ('spine','frame','lands','sole','return'):
            upper=tag.startswith('slide') or tag=='spine'
            border=-82 if upper else -85.4+.49*(-6.28 if tag=='sole' else 12.22 if tag=='return' else Z)
            masks=[((Y>=-119.2)&(Y<-107.6),(.57,.95,.002)),((Y>=-107.6)&(Y<-102.55),(.98,.107,.005)),
                   ((Y>=-102.55)&(Y<border),(.026,.028,.032))]
            if upper:masks.append(((Y>=2)&(Y<13),(.98,.106,.004)))
            if tag=='frame' or tag.startswith('base'):
                cut=-2.1-14.62*((Y>37)&(Y<56)) if root.name.startswith(('Model_R3','Model_R4')) else -2.1
                masks.append(((Y>-43)&(Z<cut),(.018,.021,.026)))
            for mask,tint in masks:
                mask=np.broadcast_to(mask,(h,w))
                color[mask]=tint;q[mask]=.303;met[mask]=.21
            # Satin ceramic grain follows the wrap, fine glossy flecks restricted to clear paint.
            noise*=.68
            for material,ts in decals.get(tag,{}).items():
                alpha=coverage(ts,w,h)
                pigment,r,m=mats[material]
                color+=(np.asarray(pigment,dtype='f')-color)*alpha[:,:,None]
                height-=alpha*.021
                q+=(r-q)*alpha;met+=(m-met)*alpha
        elif tag=='lens':
            color[Y+Z*.82<53.6]=(.01,.042,.044);noise*=.19
            edge=np.minimum(8.19-np.abs(Y-35.72),4.07-np.abs(Z-24.72))
            ao=.72+.28*np.clip(edge*2.1,0,1)
            height+=.043*np.clip(edge/.45,0,1)
        elif tag=='contact':
            u=(Y-40+.34*(Z+59))/(1+.34*.224);v=Z-.224*u
            j=np.round((-31.69-v)/1.442)
            k=np.round((u-.82*(j%2))/1.64)
            s=k*1.64+.82*(j%2);t=-31.69-j*1.442
            valid=(inner(s,t,panels[0])|inner(s,t,panels[1]))&((s+2.98)**2+(t+76.6)**2>27.8)
            dx=np.abs(u-s);dy=np.abs(v-t)
            r=np.maximum(np.maximum(dx,dy)+.41421356*np.minimum(dx,dy),0)
            f=np.clip((.713-r)/.282,0,1)*valid
            f=f*f*(3-2*f)
            height+=.171*f
            ao-=.36*valid*(1-f);q+=.09-.126*f
            color*=((.91+.77*f)*(1+.039*noise))[:,:,None]
        if tag in detail:
            # Satin grain, lightly mottled anodized film and a finer noise floor.
            if tag=='padface':
                micro=(noise+.22*np.roll(noise,1,1)+.16*np.roll(noise,-1,0))
                color*=1.+(.026*micro)[:,:,None]
                q+=.024*micro
                height+=.00122*micro
            else:
                comb=brush*.36+.22*np.roll(brush,1,0)+.42*np.roll(brush,-1,0)
                hair=comb+.47*noise+.16*np.roll(noise,1,1)
                color*=1.+(.027*hair)[:,:,None]
                height+=.00083*hair
                q+=.032*hair
        if root.name.startswith(('Model_R2','Model_R3','Model_R4')) and metal>.57 and not tag:
            # Phase-locked fine directional stain, independent of the coloured polymer charts.
            streak=np.sin(2*np.pi*(V*23+.027*np.sin(U*7.1)))+.46*np.sin(2*np.pi*(V*43+.022*np.cos(U*12.)))
            brush=brush*.78+streak*.76
            height+=.0019*streak
            q+=.021*streak
        brush*=.016 if metal>.6 else .004
        color*=np.clip(1+noise*.018+brush,.85,1.13)[:,:,None]
        q+=brush+.018*noise
        height+=noise*(.00075 if tag not in ('lens','contact') else .00019 if tag=='lens' else .0018)
        dz,dy=np.gradient(height,dv/(h-2*P),du/(w-2*P))
        n=np.stack([-dy,dz,np.ones_like(height)],axis=-1)
        n/=np.linalg.norm(n,axis=2,keepdims=True)
        cell=grid[y:y+h,x:x+w]
        color=np.clip(color,0,1)
        cell[:,:,:3]=np.rint(255*np.where(color<.0031308,12.92*color,1.055*color**(1/2.4)-.055))
        cell[:,:,3:6]=np.rint(255*np.clip(np.stack([ao,q,met],axis=2),0,1))
        cell[:,:,6:9]=np.rint(127.5+127.5*n)
    for tag,spec in areas.items():
        name=find('Porcelain' if tag in ('slide+','slide-','spine') else 'Black ' if tag=='contact' else
                  'Polarized' if tag=='lens' else 'Spine ' if tag in ('lands','sole') else 'Limestone')
        paint(tag,name,*spec)
    for k,i in palette.items():paint('',k,2048+i%8*256,2872+i//8*152,256,152,0,0,20,14)
    if root.name.startswith('Model_R4'):
        if len(palette)>40:raise RuntimeError('Palette overlaps DEB detail charts')
        for tag,(spec,key) in detail.items():paint(tag,key,*spec)
    for j,suf in enumerate(['BC','ORM','N']):
        with (out/('T_DEB01_'+suf+'.tga')).open('wb') as f:
            f.write(struct.pack('<BBB5xHHHHBB',0,0,2,0,0,S,S,24,0))
            f.write(grid[:,:,3*j:3*j+3][:,:,::-1].tobytes())
    (out/'atlas.json').write_text(json.dumps(dict(size=S,charts=areas,detail=detail if root.name.startswith('Model_R4') else {},materials=mats,slots=palette,
         channels=['sRGB BaseColor','linear CavityAO Roughness Metallic','linear DirectX tangent normal']),indent=2))
    print('DEB01 painted charts',len(mats),S,flush=True)
    return palette
