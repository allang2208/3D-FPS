"""Blender 5.1 background authoring. Save only datablocks needed for the static icon studio."""
from pathlib import Path
import bpy, sys, hashlib, json, os, struct, array
def need(v,detail):
    if not v:raise RuntimeError(str(detail))
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def state(sc):
    def matrix(m):return [round(x,6)for col in m for x in col]
    def mesh(ob):
        m=ob.data
        h=hashlib.sha256()
        for a,k,t,w in [(m.vertices,'co','f',3),(m.loops,'vertex_index','i',1),(m.polygons,'material_index','i',1)]+[(uv.data,'uv','f',2)for uv in m.uv_layers]:
            buf=array.array(t,[0])*(len(a)*w)
            a.foreach_get(k,buf);h.update(buf.tobytes())
        materials={}
        for slot in ob.material_slots:
            mat=slot.material
            if not mat:continue
            nodes=mat.node_tree
            images={}
            if nodes:
                for n in nodes.nodes:
                    image=getattr(n,'image',None)
                    if not image:continue
                    need(image.packed_file is not None,(ob.name,image.name,image.filepath))
                    images[n.name]=[image.name,hashlib.sha256(image.packed_file.data).hexdigest(),image.colorspace_settings.name]
            materials[mat.name]=[sorted((n.name,n.type)for n in nodes.nodes)if nodes else [],images]
        return dict(geometry=h.hexdigest(),verts=len(m.vertices),triangles=sum(len(f.vertices)-2 for f in m.polygons),materials=materials)
    objects={}
    for ob in sc.objects:
        state=dict(transform=matrix(ob.matrix_world),hidden=ob.hide_render,type=ob.type)
        if ob.type=='MESH':state.update(mesh(ob))
        elif ob.type=='LIGHT':state.update(power=ob.data.energy,width=ob.data.size,color=list(ob.data.color))
        elif ob.type=='CAMERA':state.update(ortho=ob.data.ortho_scale,projection=ob.data.type)
        objects[ob.name]=state
    return dict(objects=objects,active=sc.camera.name,engine=sc.render.engine,size=[sc.render.resolution_x,sc.render.resolution_y],exposure=sc.view_settings.exposure,view=sc.view_settings.view_transform,samples=sc.cycles.samples,alpha=sc.render.film_transparent)
def write(f,j):
    with f.open('x',encoding='utf8')as h:json.dump(j,h,ensure_ascii=False,sort_keys=True)
def load(f):return json.loads(f.read_bytes())
def open_scene(f):
    need(f.exists() and f.resolve()==f, f)
    bpy.ops.wm.open_mainfile(filepath=str(f),load_ui=False,use_scripts=False)
    bpy.context.view_layer.update()
    return bpy.context.scene
def author():
    mode,folder=sys.argv[sys.argv.index('--')+1:]
    root=Path(folder).resolve()
    spec=load(root/'request.json')
    for key,item in spec.items():
        source=root/item['file']
        report=root/(key+'.json')
        if report.exists():
            need(load(report)['sha256']==sha(source),source)
            continue
        need(sha(source)==item['sha256'],source)
        sc=open_scene(source)
        if mode=='extract':
            # Some original workspaces append mannequin collections when reopening the file.
            # They were absent in render_icons.py after object removal, and have no role in the icon studio.
            omitted=[ob.name for ob in sc.objects if ob.library or not (ob.name.startswith('Icon_') or ob.type=='LIGHT' or ob==sc.camera)]
            if omitted:
                keep=[ob for ob in sc.objects if ob.name not in omitted]
                for ob in keep:
                    if ob.name not in sc.collection.objects:sc.collection.objects.link(ob)
                for sub in list(sc.collection.children):sc.collection.children.unlink(sub)
                for ob in list(sc.collection.objects):
                    if ob.name in omitted:sc.collection.objects.unlink(ob)
                bpy.context.view_layer.update()
                need(not any(ob.library for ob in sc.objects),[(ob.name,ob.type)for ob in sc.objects if ob.library][:6])
            need(all(ob.type in ('LIGHT','CAMERA')or(ob.type=='MESH' and ob.name.startswith('Icon_')) for ob in sc.objects),[(ob.name,ob.type)for ob in sc.objects][:10])
            before=state(sc)
            need(sc.render.engine=='CYCLES' and sc.camera.data.type=='ORTHO' and sc.render.film_transparent,key)
            need(sum(r.get('triangles',0)for r in before['objects'].values())==item['triangles'],key)
            saved=dict(sha256=sha(source),state=before,allActions=len(bpy.data.actions),libraries=[lib.name for lib in bpy.data.libraries],removedLinkedObjects=len(omitted))
            target=root/'Studios'/(key+'.blend')
            target.parent.mkdir(exist_ok=True)
            need(not target.exists(),target)
            # A Blender library write traverses only the scene graph. The donor rig and unrelated clips remain at their own registered entries.
            bpy.data.libraries.write(str(target),{sc},path_remap='NONE',fake_user=False,compress=True)
            test=open_scene(target)
            need(len(bpy.data.libraries)==0 and len(bpy.data.actions)==0,(key,list(bpy.data.libraries),len(bpy.data.actions)))
            need(json.dumps(state(test),sort_keys=True)==json.dumps(before,sort_keys=True),key)
            saved.update(derived=sha(target),size=target.stat().st_size,actions=len(bpy.data.actions))
            write(report,saved)
        elif mode in ('build','edition'):
            need(len(bpy.data.libraries)==0 and len(bpy.data.actions)==0,key)
            need(state(sc)==item['state'] or json.dumps(state(sc),sort_keys=True)==json.dumps(item['state'],sort_keys=True),key)
            need(all(im.source!='FILE' or im.packed_file or not im.filepath for im in bpy.data.images),key)
            if mode=='edition':
                target=root/'Native'/(key+'.blend')
                target.parent.mkdir(exist_ok=True)
                need(not target.exists(),target)
                # Materialise the offline studio in an ordinary UI-capable mainfile.
                sc.render.filepath='//'+key+'.png'
                bpy.context.preferences.filepaths.save_version=0
                bpy.ops.wm.save_as_mainfile(filepath=str(target),relative_remap=False,compress=True)
                sc=open_scene(target)
                need(json.dumps(state(sc),sort_keys=True)==json.dumps(item['state'],sort_keys=True),key)
                write(report,dict(sha256=sha(source),size=target.stat().st_size,native=sha(target),state=item['state'],libraries=0,actions=0))
                continue
            sc.cycles.device='CPU'
            sc.render.use_persistent_data=False
            sc.render.filepath=str(root/'Products'/(key+'.png'))
            target=Path(sc.render.filepath)
            need(not target.exists(),target)
            target.parent.mkdir(exist_ok=True)
            bpy.ops.render.render(write_still=True)
            write(report,dict(sha256=sha(source),image=sha(target),state=item['state'],libraries=0,actions=0,device='CPU'))
        else:raise ValueError(mode)
        print('PRODUCED',key,flush=True)
author()
