"""Give the factory head the existing module contract, then verify it in a fresh commandlet."""
from pathlib import Path
import hashlib,json,os,sys
import unreal as ue
root=Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()
sys.path.insert(0,str(root/'Tools/Build'))
from ue_python_queue import require_ue_ticket
verify='-PIReadCarrier' in ue.SystemLibrary.get_command_line()
require_ue_ticket(__file__,writes=not verify)
doc=root/'Docs/Production/PistolFinal-R4-20270101'
dst=doc/('carrier-read.json' if verify else 'carrier-save.json')
def must(test,detail):
    if not test:raise RuntimeError(str(detail))
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def asset(key):
    obj=ue.load_asset(key.split('.')[0])
    must(obj and obj.get_path_name()==key,key)
    return obj
def probe(mesh):
    c=ue.new_object(ue.StaticMeshComponent)
    c.set_static_mesh(mesh)
    return c
def identity(m):
    box=m.get_bounding_box()
    return dict(mesh=m.get_path_name(),triangles=[m.get_num_triangles(i)for i in range(m.get_num_lods())],
        material=m.get_material(0).get_path_name(),bounds=[[p.x,p.y,p.z]for p in (box.min,box.max)])
def check_slots(head):
    out={}
    for name in ('blade_1','grip','pommel'):
        entry=slots[name]['factory']
        component=probe(head if name=='blade_1' else asset(entry['mesh']))
        names=[str(n)for n in component.get_material_slot_names()]
        must(names==entry['material_slot_names'],(name,names,entry['material_slot_names']))
        out[name]=names
        must(component.get_material_index(target)==(0 if name=='blade_1'else -1),name)
    return out
def inspect():
    tests={}
    for rune in ('knife_mark_wing','knife_mark_knot','knife_mark_peaks'):
        specs=slots['blade_2'][rune]['surface_materials']
        tests[rune]={}
        for name,entry in slots['blade_1'].items():
            c=probe(asset(entry['mesh']))
            hit=[(key,c.get_material_index(key))for key in specs if c.get_material_index(key)>=0]
            must(len(hit)==1,(name,rune,hit))
            slot,index=hit[0]
            must(slot in entry['material_slot_names'],(name,slot))
            before=c.get_material(index)
            material=asset(specs[slot])
            c.set_material(index,material)
            must(c.get_material(index)==material,(name,rune))
            c.set_material(index,before)
            must(c.get_material(index)==before,'restore '+rune)
            tests[rune][name]=dict(slot=slot,index=index,material=material.get_path_name(),restored=True)
        for part in ('grip','pommel'):
            c=probe(asset(slots[part]['factory']['mesh']))
            must(not any(c.get_material_index(k)>=0 for k in specs),part)
    return tests
must(not dst.exists(),'previous observation')
catalog=root/'Content/ColdSteelData/tactical-hatchet-modules.json'
slots=read(catalog)['slots']
entry=slots['blade_1']['factory']
recipe=read(root/'SourceAssets/OneHandAxe20261101/CommonRunes20261104/Factory.json')
target=recipe['target_slot']
must(target=='M_TacticalHatchet_Head_Factory_RuneCarrier' and entry['material_slot_names']==[target],'head spec')
pkg=entry['mesh'].split('.')[0]
must(pkg=='/Game/Weapons/TacticalHatchet20261101/ModulesV1/SM_TacticalHatchet_Head_Factory_RuneCarrier',pkg)
disk=root/'Content'/(pkg[6:]+'.uasset')
must(pkg not in {p.get_path_name()for p in ue.EditorLoadingAndSavingUtils.get_dirty_content_packages()},'dirty package')
head=asset(entry['mesh'])
record=dict(ticket=os.environ['FPSGAME_QUEUE_BATCH'],before=identity(head),catalog=sha(catalog),source=sha(Path(__file__)),pre=sha(disk))
must(record['before']['material']==recipe['material'],'base material changed')
if not verify:
    guard=read(doc/'carrier-input.json')
    must(guard['pre']==sha(disk) and guard['catalog']==sha(catalog),'concurrent change')
    original=identity(asset(recipe['mesh']))
    must(original['triangles']==record['before']['triangles']and original['bounds']==record['before']['bounds'],('factory geometry mismatch',original,record['before']))
    # Set the slot last. Calling SetMaterial after a rename can copy the base name back.
    materials=head.get_editor_property('static_materials')
    must(len(materials)==1 and str(materials[0].get_editor_property('material_slot_name'))==recipe['slot'],'unexpected previous slot')
    head.modify()
    item=materials[0]
    item.set_editor_property('material_slot_name',ue.Name(target))
    materials[0]=item
    head.set_editor_property('static_materials',materials)
    record['slots']=check_slots(head)
    must(identity(head)==record['before'] and sha(disk)==guard['pre'],'mesh or file drift')
    must(ue.EditorLoadingAndSavingUtils.save_packages([head.get_outermost()],False),'carrier save failed')
    must(sha(disk)!=guard['pre'],'unchanged package')
else:
    saved=read(doc/'carrier-save.json')
    must(saved['after']==sha(disk)and saved['before']==identity(head),'cold read')
    record['slots']=check_slots(head)
    record['runes']=inspect()
record['after']=sha(disk)
with dst.open('x',encoding='utf-8')as fp:json.dump(record,fp,ensure_ascii=False,indent=2)
ue.log('PI_HATCHET_R4_DONE '+str(dst))
