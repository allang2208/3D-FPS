import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths10 import *
from design10 import *
import copy
def apply(catalog,layer=None):
    if layer is None:layer=read(HERE/'module_layer.json')
    catalog=copy.deepcopy(catalog)
    if catalog.get('facility_revision')=='BlackoutR10':return catalog
    if catalog.get('blackout_revision')!='BlackoutR9':raise RuntimeError('R9 base required')
    for index,m in enumerate(catalog['modules']):
        if m['id'] in layer:catalog['modules'][index]=copy.deepcopy(layer[m['id']])
    # Only remove superseded living-wing dressing. Preserve all live mesh
    # choices, branch-dependent surfaces, glass and gameplay dependencies.
    from recipe import refs
    active={path.split('.')[0] for path in refs(catalog)}
    def unused_living_mesh(path):
        return (path.startswith('/Game/Dungeons/TunnelStyleLiving20261112/') and
                '/SM_' in path and path.split('.')[0] not in active)
    # Never pass authoring folders or travel destinations to the object loader.
    for m in catalog['modules']:
        def field(*names):
            node=m
            for key in names:node=node.get(key) if isinstance(node,dict) else None
            return node if isinstance(node,str) else None
        metadata={field('authoring','executive_workstations','mesh_group'),field('wall_art','source'),
                  field('reward_exit','return_portal','destination')}
        m['runtime_assets']=[path for path in m.get('runtime_assets',[]) if path not in metadata and not unused_living_mesh(path)]
    for m in catalog['modules']:
        for p in m['parts']:
            if p['mesh'].startswith('/Game/Dungeons/FacilityPowerToneR8/Meshes/SM_R8P_') and 'collision' not in p:
                p.update(collision=False,affects_navigation=False,fluid=False)
    for signs in catalog['facility_flow']['route_pair_signs'].values():
        for parts in signs.values():
            for p in parts:p.setdefault('materials',[])
    catalog['floor_joint']=dict(mesh=GAME+'/Kit/SM_B9_ExpansionSill',materials=[
        '/Game/Dungeons/FacilityFreightToneR8/Materials/MI_R8F_DiamondPlate.MI_R8F_DiamondPlate'],
        instanced=True,collision=True,affects_navigation=False,cast_shadow=False,fluid=False)
    freight=next(m for m in catalog['modules'] if m['id']=='FreightTransfer_WarehouseLink')
    ramp=copy.deepcopy(catalog['floor_joint'])
    ramp.update(id='Blackout.TrolleyRamp',mesh=GAME+'/Kit/SM_B9_FreightRamp',
        position=[900,-1950,0],yaw=90,scale=[1,1,1],affects_navigation=True,instanced=False)
    freight['parts'].append(ramp)
    freight['runtime_assets']=sorted(set(freight['runtime_assets'])|set(refs(ramp)))
    freight['walk_polyline']=[p for p in freight['walk_polyline'] if p[1]>-1830]+[[900,-1830,61.15],[900,-1972.5,1.6],[900,-1980,0]]
    catalog['facility_revision']='BlackoutR10'
    return catalog
def layer_for(c,imported):
    from recipe import refs
    layer={}
    original=read(OLD/'imports.json')
    oldkit=read(BATCH/'kit-before.json');newkit=read(BATCH/'kit.json')
    for m in copy.deepcopy(c['modules']):
        name=m['id']
        if not name.startswith('B9_'):continue
        zone=m['zone'];k=int(name[-1])-1
        L,H,D,W,side,A,B=profile(zone,k)
        m['max'][2]=H+20
        for cell in m['cells']:cell['max'][2]=H+20
        post=m['runtime_actors'][0]
        post['position'][2]=(H+min(D,0))/2
        post['extent'][2]=(H-min(D,0))/2+20
        for p in m['parts']:
            key=p['mesh'].split('/')[-1].split('.')[0]
            tag=p['id'].split('.')[-1]
            if key in newkit:
                slots=original[key]['slots']
                mats={oldkit[key]['slots'][slot]:p['materials'][i] for i,slot in enumerate(slots)}
                p['mesh']=imported[key]['asset']
                p['materials']=[mats[newkit[key]['slots'][i]] for i in imported[key]['slots']]
            if 'Cage' in tag or tag.startswith('Luminaire'):p['position'][2]=H-2.5
            if not tag.startswith(('Gauge','Plate','Bay')):continue
            j=int(tag[-1])
            if k==2 and tag.startswith('Bay'):
                j=1
                p['id']='Blackout.Bay1'
            s,e,h=[(152,A,0),(B,L-152,D)][j]
            x=(s+e)//2
            sign=side*(-1 if j==0 else 1)
            # Use the shell's actual inner faces. Both machinery pads are on
            # the wide side of their bay, gauges & plates on the recessed side.
            inner=W-(86 if j==0 else 26)
            if tag.startswith('Bay'):
                p.update(position=[x,sign*(W-104),h],yaw=180 if sign>0 else 0)
                p['scale'][0]=min(1.,(e-s-82.)/274.)
                continue
            sc=min(1.,(H-h-210.)/184.)
            p['scale']=[sc,1,sc]
            if tag.startswith('Gauge'):
                p['position']=[x,-sign*(inner-1),h+136]
            else:
                p['position']=[x,-sign*(inner-1.95),h+146+151*sc]
        for l in m['lights']:
            if 'Pilot' in l['id']:
                j=int(l['id'][-1]);sign=side*(-1 if j==0 else 1)
                l['position'][1]=-sign*(W-(86 if j==0 else 26)-43)
                l['position'][2]+=23
            else:
                l['position'][2]=H-24.5
        m['runtime_assets']=sorted(set(refs(m)))
        layer[name]=m
    return layer
if __name__=='__main__':
    newkit=read(BATCH/'kit.json')
    virtual={k:dict(slots=list(range(len(row['slots']))),asset=GAME+'/Kit/'+k) for k,row in newkit.items()}
    c=read(BATCH/'live.json')
    write(ROOT/'Saved/FacilityR10/FitB/snapshot.json',apply(c,layer_for(c,virtual)))
