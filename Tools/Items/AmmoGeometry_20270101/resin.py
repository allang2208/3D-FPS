"""Conforming resin label panels. Region boundaries replace four superposed label meshes."""
import bpy, math
from mathutils import Matrix
from math import sin,pi

def height(x,y,top):
    e=min(1,max(0,(5.55-abs(x))/.65))
    phase=min(1,max(0,(abs(y)-.26)/3.17))
    amount=e*max(0,sin(phase*pi))**.52*max(0,sin(min(1,max(0,(x+5.6)/11.2))*pi))**.22
    ripple=.021*sin(x*8.7+y*12.2)*sin(y*18.3)*(1-amount*.7)*amount
    return .24+(.91*amount+ripple if top else -.735*amount-ripple)

def make(folder,profiles):
    for lod in range(3):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        sc=bpy.context.scene
        sc.unit_settings.system='METRIC';sc.unit_settings.scale_length=.01
        xx=[-6,-5.58,-4.9,-3.31,0,2.81,3.69,4.75,4.9,5.58,6]
        yy=[0,.14,.485,1.005,1.83,2.655,3.155,3.43,4.]
        if lod<2:xx.extend([-5.35,-4.35,-1.6,1.6,5.35]);yy.append(.26)
        if lod==0:xx.extend([-5.48,-5.03,-.8,.88,5.03,5.48]);yy.extend([.35,.71,1.35,2.27,3.05,3.34])
        if lod==2:
            xx=[-6,-5.58,-4.9,-3.31,0,2.81,4.9,5.58,6]
            yy=[0,.14,.485,1.83,3.155,3.43,4.]
        xx.sort();yy=sorted(yy+[-a for a in yy if a])
        vs=[];fs=[];uvs=[];smooth=[];idx={}
        def idx3(i,j,top):
            if (i,j,top) not in idx:
                idx[i,j,top]=len(vs)
                vs.append((xx[i],yy[j],height(xx[i],yy[j],top)))
            return idx[i,j,top]
        def uv(key,u,v):
            x,y,w,h=profiles['regions'][key]
            return ((x+8+(w-16)*u)/4096,1-(y+h-8-(h-16)*v)/4096)
        def face(ids,key='foil',st=None,soft=False):
            if st is None:st=[(0,0),(1,0),(1,1),(0,1)]
            fs.append(ids);uvs.append([uv(key,*a) for a in st]);smooth.append(soft)
        boundary={}
        for j in range(len(yy)-1):
            for i in range(len(xx)-1):
                x=(xx[i]+xx[i+1])/2;y=(yy[j]+yy[j+1])/2
                if abs(y)<.14 and abs(x)>5.58:continue
                corners=[(i,j),(i+1,j),(i+1,j+1),(i,j+1)]
                for a,b in zip(corners,corners[1:]+corners[:1]):
                    if (b,a) in boundary:del boundary[b,a]
                    else:boundary[a,b]=True
                key='foil';cx=cy=0;w,h=12,8
                if -3.31<x<2.81 and .485<abs(y)<3.155:
                    key='primary' if y>0 else 'secondary';cx=-.25;cy=math.copysign(1.82,y);w,h=6.12,2.67
                elif lod<2 and 3.69<x<4.75 and 1.005<abs(y)<2.655:
                    key='small_label';cx=4.22;cy=math.copysign(1.83,y);w,h=1.06,1.65
                face([idx3(a,b,True) for a,b in corners],key,
                     [((xx[a]-cx)/w+.5,(yy[b]-cy)/h+.5) for a,b in corners],True)
                face([idx3(a,b,False) for a,b in reversed(corners)],'foil',
                     [(.5-xx[a]/12,.5+yy[b]/8) for a,b in reversed(corners)],True)
        for a,b in boundary:
            face([idx3(*a,False),idx3(*b,False),idx3(*b,True),idx3(*a,True)])
        # Broken end crimps stop at the two tear notches.
        def strip(cx,cy,w,h,key):
            k=len(vs)
            for z in [.226,.257]:
                for sx,sy in [(-1,-1),(1,-1),(1,1),(-1,1)]:vs.append((cx+sx*w/2,cy+sy*h/2,z))
            for ids in [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]:
                face([k+i for i in ids],key)
        if lod<2:
            for y in (-3.86,3.86,0):strip(0,y,11.12 if not y else 11.4,.13,'foil')
        if lod==0:
            for side in (-1,1):
                for j in range(6):
                    for end in [-1,1]:strip(side*5.80+(j-2.5)*.047,end*2.014,.021,3.71,'aluminum')
        lo=min(p[2] for p in vs);hi=max(p[2] for p in vs)
        vs=[(x,y,(z-lo)*1.664566755/(hi-lo)) for x,y,z in vs]
        name='SM_Search_Resin'
        mesh=bpy.data.meshes.new(name);mesh.from_pydata(vs,[],fs);mesh.update()
        layer=mesh.uv_layers.new(name='UVMap')
        for f,uvset,soft in zip(mesh.polygons,uvs,smooth):
            f.use_smooth=soft
            for li,coord in zip(f.loop_indices,uvset):layer.data[li].uv=coord
        ob=bpy.data.objects.new(name,mesh);sc.collection.objects.link(ob)
        mesh.materials.append(bpy.data.materials.new('M_SM_Resin'))
        ob.select_set(True);bpy.context.view_layer.objects.active=ob
        bpy.ops.object.modifier_add(type='TRIANGULATE')
        bpy.ops.object.modifier_apply(modifier=ob.modifiers[-1].name)
        if lod==0:
            bpy.ops.mesh.primitive_cube_add(size=1,location=(0,0,.8322833775))
            hull=bpy.context.object;hull.name='UCX_'+name+'_00';hull.scale=(12,8,1.664566755)
            bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
            ob.select_set(True);bpy.context.view_layer.objects.active=ob
        bpy.ops.export_scene.fbx(filepath=str(folder/(name+('' if not lod else '_LOD'+str(lod))+'.fbx')),
            use_selection=True,object_types={'MESH'},global_scale=1,apply_unit_scale=True,apply_scale_options='FBX_SCALE_ALL',
            axis_forward='-Y',axis_up='Z',bake_space_transform=True,mesh_smooth_type='FACE',use_mesh_modifiers=True,
            use_tspace=True,path_mode='STRIP',add_leaf_bones=False)
