"""Organize editable local geometry by room. UE is authoritative for live effects and final shading."""
import bpy,sys,re
from pathlib import Path
from mathutils import Matrix,Vector,Quaternion
sys.path.insert(0,str(Path(__file__).resolve().parent))
from stage import *
rows=read(base/'Rooms/index.json');frames=read(base/'uv_audit.json')
materials=read(base/'finishes.json')
lookup={v['path']:k for k,v in rows.items()}
snapshot=read(project/'Work'/r.name/'inventory.json')
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.name='Harbor Apartment R22'
scene.unit_settings.system='METRIC'
rooms={};mesh_data={};shared={};count=0
def grouping(label,k):
    if rows[k]['proxy']:return '90 Collision - hidden'
    for pat,title in [('Living|TV|MediaConsole|Soundbar|PracticalLights|CoffeeTable','01 Lounge'),('Kitchen|Dining|KP_|KR_|Fridge','02 Kitchen and dining'),('Bed2|BP_','03 Bedroom east'),('Bed3','04 Bedroom south'),('Office|Master|Cyber|Workstation','05 Study'),('Gym|Rower|Dumbbell|Trainer|Locker|Weights|Treadmill|Bath2','06 Gym'),('Bath|Shower|Laundry|Washer|Vanity|Service','07 Bath and utility'),('Door|Entry|Corridor|Hall|Foyer|Landing','08 Circulation'),('Balcony|Glass|Window|Facade|Rail','09 Balcony and glazing'),('Floor|Roof|Wall|Foundation|Ceiling','10 Envelope')]:
        if re.search(pat,label):return title
    return '11 Fixtures and routing'
def swatch(role,source):
    name=role if role in materials else (source or 'Unassigned').split('/')[-1]
    if name in shared:return shared[name]
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    bs=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    if role in materials:
        contract=materials[role];origin,color,period,strength,low,high,metal=contract['params']
        m['UE_finish']=contract['path'];m['metres_per_repeat']=period
        for ch in ('albedo','normal','rough'):m['UE_'+ch]=contract[ch] or ''
        bs.inputs['Metallic'].default_value=metal;bs.inputs['Roughness'].default_value=(low+high)*.5
    else:
        color=(.045,.05,.055);m['UE_source']=source or ''
        if re.search('Warm|Amber|Light|Cyan|Diffuser|Guide',name):
            color=(.20,.78,.94) if re.search('Cyan|Cool',name)else (1,.59,.26)
            bs.inputs['Emission Color'].default_value=(*color,1);bs.inputs['Emission Strength'].default_value=1.3
        if 'Glass' in name:
            color=(.20,.26,.30);bs.inputs['Transmission Weight'].default_value=.9
            bs.inputs['Roughness'].default_value=.065
    bs.inputs['Base Color'].default_value=(*color,1)
    m.diffuse_color=(*color,1);shared[name]=m;return m
for a in snapshot['actors']:
    for c in a['comps']:
        k=lookup.get(c['mesh'])
        if not k:continue
        row=rows[k]
        title=grouping(a['label'],k)
        if title not in rooms:
            col=bpy.data.collections.new(title);scene.collection.children.link(col);rooms[title]=col
            if title.startswith('90'):col.hide_viewport=True;col.hide_render=True
        if k not in mesh_data:
            f=base/('RoomsT' if frames[k]['explicit'] else 'Rooms')/(k+'.fbx')
            bpy.ops.object.select_all(action='DESELECT')
            bpy.ops.wm.fbx_import(filepath=str(f),use_custom_normals=True)
            o,=[o for o in bpy.context.selected_objects if o.type=='MESH']
            o.data.transform(o.matrix_world.copy())
            o.data.name=k;o.data['UE_original']=c['mesh'];o.data['source_fbx']=str(f)
            o.data['slot_names']='|'.join(row['slots'])
            for i,m in enumerate(o.material_slots):
                m.material=swatch(row['roles'][i],c['mats'][i])
            mesh_data[k]=o.data
            bpy.data.objects.remove(o,do_unlink=True)
        inst=bpy.data.objects.new(a['label']+' · '+c['id'],mesh_data[k])
        rooms[title].objects.link(inst)
        for i,slot in enumerate(inst.material_slots):
            if row['roles'][i]=='Original':
                slot.link='OBJECT';slot.material=swatch('Original',c['mats'][i])
        p,q,s=c['t']
        basis=Matrix.Diagonal((1.,-1.,1.))
        rot=basis@Quaternion((q[3],q[0],q[1],q[2])).to_matrix()@basis
        inst.matrix_world=Matrix.LocRotScale(basis@Vector(p)*.01,rot,Vector(s))
        inst['actor']=a['obj'];inst['component']=c['id'];inst['collision_profile']=c['profile'];count+=1
if set(mesh_data)!=set(rows):raise RuntimeError('incomplete editable source')
scene['purpose']='Linked editable static components. UE owns cable physics, collisions, device animations and final PBR shader graphs.'
scene['UE_map']=snapshot['map']
scene['component_count']=count
bpy.ops.object.select_all(action='DESELECT')
bpy.data.orphans_purge(do_recursive=True)
bpy.ops.wm.save_as_mainfile(filepath=str(base/'ApartmentR22.blend'),compress=True)
print('AP22 editable components',count,len(mesh_data),flush=True)
