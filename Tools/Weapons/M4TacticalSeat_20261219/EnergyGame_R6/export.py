"""Export triangulated split-corner meshes in the same component space/bone as the current modular rifle.
Body surfaces use tangent-space maps. Optical parts use parametric UV1 on a single opaque layer."""
import sys,bpy,json,math,numpy as np
from math import cos,sin,pi,tau
from pathlib import Path
dst,tmp=map(lambda s:Path(s).resolve(),sys.argv[sys.argv.index('--')+1:][:2])
src=dst.parent/'EnergyFinish_R5'
contracts=dst.parents[2]/'M4FrostArcane_20261213'/'Contracts'/'m4_exact_contracts.json'
M=np.array(json.loads(contracts.read_text('utf8'))['wpn_root_matrix_world'])
bpy.ops.wm.open_mainfile(filepath=str(src/'M4_Energy_Finish_R5.blend'),load_ui=False,use_scripts=False)
sc=bpy.context.scene
bpy.context.preferences.filepaths.save_version=0
def unit(a):return a/np.maximum(np.linalg.norm(a,axis=-1,keepdims=True),1e-10)
def group(label):
    c=bpy.data.collections.new(label);sc.collection.children.link(c);return c
play=group('10 | EA R6   •   game meshes')
record=[]
def output(name,p,f,n,uv,uv1,mat,slot):
    me=bpy.data.meshes.new('EA6_'+name)
    me.from_pydata((p*.001).tolist(),[],f.tolist());me.update()
    for j,T in enumerate([uv,uv1]):
        layer=me.uv_layers.new(name='UV'+str(j))
        layer.data.foreach_set('uv',np.ascontiguousarray(T,dtype='f').ravel())
    me.polygons.foreach_set('use_smooth',np.ones(len(f),bool))
    me.normals_split_custom_set(n.reshape(-1,3).tolist());me.update()
    ob=bpy.data.objects.new('EA6_'+name,me);me.materials.append(mat);play.objects.link(ob)
    ob['ue_slot']=slot;ob['ue_parent']='WPN_root'
    pos=(p*.001@M[:3,:3].T+M[:3,3])/[.01,-.01,.01]
    no=unit((n@M[:3,:3].T)*[1.,-1.,1.])
    uv=uv.copy();uv1=uv1.copy();uv[:,:,1]=1.-uv[:,:,1];uv1[:,:,1]=1.-uv1[:,:,1]
    entry={'name':name,'file':name+'.bin','slot':slot,'bone':'WPN_root','vertices':len(p),'triangles':len(f),'uv_sets':2}
    with (dst/'Export'/entry['file']).open('wb') as h:
        h.write((json.dumps(entry)+'\n').encode('utf8'));pos.astype('f').tofile(h);f.astype('i').tofile(h)
        no.astype('f').tofile(h);uv.astype('f').tofile(h);uv1.astype('f').tofile(h)
    record.append(entry)
def metal(key):
    mat=bpy.data.materials.new('R6 • '+key)
    mat.use_nodes=True;t=mat.node_tree;ln=t.links.new;p=t.nodes.get('Principled BSDF')
    for j,tag in enumerate(['BC','ORM','N_GL']):
        im=bpy.data.images.load(str(dst/'Textures'/('T_EA6_'+key+'_'+tag+'.png')))
        im.colorspace_settings.name='sRGB' if tag=='BC' else 'Non-Color'
        tex=t.nodes.new('ShaderNodeTexImage');tex.image=im;tex.location=(-931,552-395*j)
        if tag=='BC':bc=tex.outputs[0]
        if tag=='ORM':
            sep=t.nodes.new('ShaderNodeSeparateColor');sep.location=(-517,90)
            ln(tex.outputs[0],sep.inputs[0]);ln(sep.outputs[1],p.inputs['Roughness']);ln(sep.outputs[2],p.inputs['Metallic'])
            mult=t.nodes.new('ShaderNodeMixRGB');mult.location=(-432,425);mult.blend_type='MULTIPLY';mult.inputs[0].default_value=.41
            ln(bc,mult.inputs[1]);ln(sep.outputs[0],mult.inputs[2]);ln(mult.outputs[0],p.inputs['Base Color'])
        if tag=='N_GL':
            nm=t.nodes.new('ShaderNodeNormalMap');nm.location=(-465,-266);ln(tex.outputs[0],nm.inputs['Color']);ln(nm.outputs[0],p.inputs['Normal'])
    return mat
for key,slot in [('Action','Body_001'),('Front','M_M4Energy_Hardware')]:
    d=np.load(tmp/(key+'_low.npz'));frames=np.load(tmp/(key+'_frame.npz'));uv=np.load(tmp/(key+'_uv.npy'))
    output(key,d['p'],d['f'],frames['n'],uv,uv,metal(key),slot)
def optical(core):
    points=[];faces=[];normals=[];maps=[];zone=[]
    def vert(p,n,uv,k):
        points.append(p);normals.append(n);maps.append(uv);zone.append((k+.012*uv[0],.5+.02*uv[1]))
    def tri(a,b,c):
        p,q,r=(np.array(points[k]) for k in (a,b,c))
        if np.dot(np.cross(q-p,r-p),normals[b])<0:b,c=c,b
        faces.append((a,b,c))
    def strip(start,j,k,w):
        if not j or not k:return
        a=start+w*j+k;tri(a-w-1,a-w,a);tri(a-w-1,a,a-1)
    if core:
        for s in (-1,1):
            centre=len(points);vert((-s*23.71,-132.4,72.67),(-s,0.,0.),(.5,.5),.15)
            for i in range(1,7):
                r=i/6
                for j in range(56):
                    a=tau*j/56
                    vert((-s*(20.1+3.61*(1-r*r)),-132.4-12.33*r*cos(a),72.67+12.33*r*sin(a)),(-s,-.585*r*cos(a),.585*r*sin(a)),(.5+r*.5*cos(a),.5+r*.5*sin(a)),.15)
                for j in range(56):
                    b=centre+1+(i-1)*56+j;d=centre+1+(i-1)*56+(j+1)%56
                    if i==1:tri(centre,b,d)
                    else:tri(b-56,d-56,b);tri(d-56,b,d)
            start=len(points)
            for i in range(5):
                f=i*.25;w=f*2-1;r=22.54+w*.992
                for j in range(73):
                    a=tau*j/72
                    vert((-s*(19.11+.626*(1-w*w)),-132.4-r*cos(a),72.67+r*sin(a)),(-s,-1.29*w*cos(a),1.29*w*sin(a)),(j/72,f),.45)
                    strip(start,i,j,73)
        shaft=bpy.data.objects['EA  /  original axial field']
        me=shaft.data;me.calc_loop_triangles()
        for f in me.loop_triangles:
            m=len(points)
            for loop in f.loops:
                co=shaft.matrix_world@me.vertices[me.loops[loop].vertex_index].co
                vert(tuple(co*1000.),tuple(me.corner_normals[loop].vector),tuple(me.uv_layers[0].data[loop].uv),.85)
            tri(m,m+1,m+2)
        # Preview the core from the same layered source in Blender. UE uses the UV1 branch in M_EA6_Core.
        mat=bpy.data.materials['M_Preview_Core']
    else:
        for s in (1,-1):
            for ch,u in enumerate([143.27,149.18]):
                part=ch+(0 if s==1 else 2);start=len(points)
                for i in range(5):
                    a=i*.5-1
                    for j in range(7):
                        b=j/3.-1;h=7.385-.274*abs(b)**6
                        vert((-s*(17.473+.168*(1-b*b)*(1-a**10)), -u-b*.874,18.68+a*h),(-s,-b*.36,a*.023),((part*1024+512+np.clip(b*.874,-.782,.782)*s*612)/4096,.5+a*.494),.21+.43*ch)
                        strip(start,i,j,7)
        mat=bpy.data.materials['EA R5 | Vertical emitter']
    f=np.array(faces);v=np.array(points);norm=unit(np.array(normals)[f])
    # Preserve seam wedges and weld only the shaft's identical positions.
    _,indices,inv=np.unique(np.round(v,6),axis=0,return_index=True,return_inverse=True)
    output('Core' if core else 'Status',v[indices],inv.ravel()[f],norm,np.array(maps)[f],np.array(zone)[f],mat,'M_M4Energy_PlasmaCore' if core else 'M_M4Energy_Accents')
optical(True);optical(False)
(dst/'Export'/'parts.json').write_text(json.dumps(record,indent=2))
for c in sc.collection.children:
    if c.name.startswith(('01  |','05   |','06   |','07   |','08   |')):c.hide_viewport=True;c.hide_render=True
sc['purpose']='M4 Energy R6  /  LOD0, two baked atlases, optical proxies. Use R5 file for original editable parts.'
sc['source_path']='../EnergyFinish_R5/M4_Energy_Finish_R5.blend'
sc.render.filepath='//EA_R6.png'
for im in bpy.data.images:
    if im.source=='FILE' and im.filepath and not im.packed_file:im.filepath=bpy.path.relpath(bpy.path.abspath(im.filepath),start=str(dst))
notes=bpy.data.texts.new('EA R6 | Readme')
notes.write('10 is the game LOD0. 01 and 05 to 08 are hidden source layers. Swap them only as a group. The original rig, hands and electric arcs are retained in Unreal. Optical proxy shading here is a placeholder for M_EA6_Core and M_EA6_Status in UE.')
bpy.ops.wm.save_as_mainfile(filepath=str(dst/'M4_Energy_R5_Game.blend'),relative_remap=False,compress=True)
print('SAVED PARTS',[(a['name'],a['triangles']) for a in record],flush=True)
