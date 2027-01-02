"""Resolve current per-host equipment options, all physical slot combinations and item ownership."""
import json,hashlib,itertools
from pathlib import Path
def catalog(d,weapon,cls,tool):
    get=lambda n:json.loads((d/n).read_bytes())
    src=get(('tool'if tool else cls)+'-gunsmith.json')
    if tool:assert weapon in {x['id']for x in src['weapons']}
    else:assert weapon==src['weapon']
    library={};excluded=[]
    for col in src['columns']:
        slot=col['key'];queue=list(col.get('options',[]))
        if 'options_library'in col:
            f=get(col['options_library'])
            if 'options_column'in col:f=next(c for c in f['columns']if c['key']==col['options_column'])
            queue+=f['options']
        options={}
        for t in queue:
            id=t['id']
            rule=''
            if id in col.get('excluded_options',[]):rule='excluded_options'
            elif (tool or slot=='blade_material')and t.get('weapons') and weapon not in t['weapons']:rule='weapons'
            elif slot=='rune':
                pool={'strength_rune','haste_rune','resonance_rune','erosion_rune','conduction_rune'}
                if cls=='thunder-god-hammer':pool.update(['lei_ming_rune','hui_xiang_rune'])
                if cls=='runebound-warhammer':pool.update(['swift_mana_rune','destruction_mana_rune'])
                if id not in pool:rule='IsWarhammerRune'
            if rule:excluded.append([slot,id,rule]);continue
            assert id not in options,(slot,id)
            options[id]=t['name']
        if options:library[slot]=options
    return library,excluded
def derive(d,weapon,cls,tool):
    get=lambda n:json.loads((d/n).read_bytes())
    mod=get(cls+'-modules.json')
    lib,excluded=catalog(d,weapon,cls,tool)
    assert mod['weapon']==weapon and mod['drive_bone']=='WPN_root'
    menus={}
    for k in mod['module_slots']:
        choices=mod['slots'][k]
        assert set(choices)==set(lib.get(k,{}))|{'factory'},(k,set(choices),lib.get(k))
        for r in choices.values():
            assert not r.get('rotation_deg') and not r.get('scale'),r
        menus[k]=choices
    combinations=[];pairs=[];sha=hashlib.sha256()
    for ids in itertools.product(*menus.values()):
        s=dict(zip(menus,ids));parts={k:menus[k][id]for k,id in s.items()}
        def local(slot):
            t=parts[slot];p=tuple(t.get('location_cm',[0.,0.,0.]))
            additional=parts['shaft'].get('head_offset_cm') if slot=='head'else parts['grip'].get('pommel_offset_cm')if slot=='pommel'else None
            return tuple(a+b for a,b in zip(p,additional)) if additional else p
        resolved={}
        for k,r in parts.items():
            if r.get('hidden') and k!=mod['root_slot']:continue
            p=local(k)
            if 'parent_slot'in r:p=tuple(a+b for a,b in zip(p,local(r['parent_slot'])))
            resolved[k]=p
        if tool:
            assert ('fitting'in resolved)==(s['fitting']!='factory')
            if 'fitting'in resolved:assert resolved['fitting']==resolved['head']
            assert resolved['head'][2]==(12 if s['shaft']=='long_haft'else 0)
        else:
            expected=92.5 if cls=='warhammer'else 91.6
            assert abs(resolved['hammer_heads'][2]-expected)<2.e-5
            assert abs(resolved['grip'][2]-40.5)<2.e-5
            assert abs(resolved['pommel'][2]+8.5)<2.e-5
            if [s['head_mount'],s['hammer_heads']] not in pairs:pairs.append([s['head_mount'],s['hammer_heads']])
        item=[ids,resolved]
        sha.update(json.dumps(item,sort_keys=True).encode());combinations.append(item)
    summary=dict(weapon=weapon,slots=lib,excluded=excluded,root=mod['root_slot'],drive=mod['drive_bone'],mount=mod['bone_mount'],head_seat_pairs=pairs,physical_count=len(combinations),placements_sha256=sha.hexdigest(),components=menus)
    if not tool:
        info=get('items.json')
        assert info[weapon]['tool_viewmodel']==info['ue_steel_warhammer']['tool_viewmodel']
        summary.update(hand=info[weapon]['tool_viewmodel'],rune_surfaces=mod['slots'].get('rune',{}))
        if cls=='warhammer':
            z=get('zhanmadao-modules.json')
            grip=z['slots']['grip']['pojun_longhaft']
            shift=grip['pommel_offset_cm']
            contacts={n:[x+y for x,y in zip(r['location_cm'],shift)] for n,r in z['slots']['pommel'].items()if 'location_cm'in r}
            summary.update(pojun=dict(item='ue_zhanmadao',motion_owner=weapon,grip=grip,pommel_centers=contacts))
    return summary,combinations
