"""Art and topology layer on top of the original six authoring sources.
The 120 legacy placements stay available in the original, versioned input bank."""
from pathlib import Path
import sys,math,copy,re
sys.path.insert(0,str(Path(__file__).resolve().parent))
from batch import *
from design import *

TITLES={'FacilityEntrancePassage':'工坊后通道','FacilityReceptionHall':'接待大厅','FacilityTransit':'分流大厅',
 'BossConfluence':'下层汇流厅','AbandonedDataArchive':'数据档案中心','BossPumpHall':'深层泵站','Treasure':'物资储藏室'}
ROOMS={
 'freight':['货物中转站','废弃货仓','地下货运车站'],
 'medical':['医生办公室','隔离病房','解剖剧场'],
 'treatment':['支护缺口','焚化处理厅','烟气净化站'],
 'staff_living':['员工宿舍','淋浴更衣室','员工休闲厅'],
 'ecology':['育苗间','水培实验室','失控生态舱'],
 'power':['配电廊','发电机大厅','蓄能总控厅']}
TONES={'freight':(.78,.85,1.),'medical':(.70,.93,1.),'treatment':(1.,.71,.48),
 'staff_living':(1.,.84,.66),'ecology':(.66,.97,.84),'power':(.63,.79,1.),'common':(.76,.86,.98)}
def refs(x):
    if isinstance(x,str) and x.startswith('/Game/'):yield x
    elif isinstance(x,list):
        for y in x:yield from refs(y)
    elif isinstance(x,dict):
        for k,y in x.items():
            if k!='runtime_assets':yield from refs(y)
def grade(zone):
    return dict(contrast=1.02,saturation={'ecology':.84,'staff_living':.82}.get(zone,.80),
        exposure_bias=-.05,vignette=.18,bloom=.10,indirect_intensity=1.52,local_exposure_shadow_contrast=.56,
        offset_shadows=[.0006,.0006,.0007,0],saturation_midtones=[.92,.96,.92,1] if zone=='ecology' else [.91,.91,.90,1],
        color_grading_lut='',color_grading_intensity=0.,film_grain=0.)
def keylight(m,zone,lord):
    # Preserve authored lamp positions, stove pilots, furnace fire and emergency reds.
    lights=m['lights']
    shadows=sorted((i for i,x in enumerate(lights) if x.get('cast_shadows')),
        key=lambda i:-lights[i]['intensity'])[:4 if lord else 3]
    if not shadows and len(lights)>=3:
        good=[i for i,x in enumerate(lights) if x.get('type')=='rect' and x['position'][2]>220]
        if good:shadows=[max(good,key=lambda i:lights[i]['intensity'])]
    for i,x in enumerate(lights):
        if 'radius' not in x:x['radius']=x['optimized_radius_cm']
        col=x.get('color',[1,1,1]);tone=TONES[zone]
        bulb=x.get('type') in ('spot','point',None)
        accent=min(col)<max(col)*.53
        fill=x.get('role') in ('fill','bounce','ambient') or 'bounce' in x.get('id','').lower()
        # Create asymmetric dead bays between working lights without random flicker.
        if not accent:x['color']=[round(v*(.43+.57*t),4) for v,t in zip(col,tone)]
        if not bulb:
            x['intensity']=round(x['intensity']*(.56 if fill else .91 if i in shadows or lord or accent else (.61,.83,.77,.88)[i%4]),3)
            rad=x['radius']*(.84 if fill else .98)
        else:
            factor=min(1.,max(.06,x['intensity']/460))
            x['intensity']=round((1.48 if fill else 3.75 if not accent else 2.34)*factor,3)
            x['falloff_exponent']=7.4 if accent else 6.6
            rad=max(310,min(1520 if lord else 1240,x['radius']*1.08))
        x.update(radius=rad,optimized_radius_cm=rad,max_draw_distance_cm=4200,fade_range_cm=700,
                 cast_shadows=i in shadows,volumetric_scattering_intensity=0.,source_radius=16 if bulb else 3,
                 source_length=0.,indirect_lighting_intensity=.70 if fill else 1.04)
        x.pop('light_function',None)
    for actor in m.get('runtime_actors',[]):
        if actor['type']=='post_process':actor.update(grade(zone))

def transfer(zone,k,parts_for):
    code=ZONES[zone][0];name=title(zone,k)
    L,H,D,W,side,A,B=profile(zone,k)
    stem=name[3:]
    parts=[];lights=[]
    def add(id,suffix,x=0,y=0,z=0,yaw=0):
        parts.append(parts_for(zone,id,'SM_B9_'+suffix,[x,y,z],yaw))
    def spot(id,x,y,z,tone,power,radius,shadow=False,angle=56,pitch=-90,yaw=0):
        lights.append(dict(id=name+'.'+id,type='spot',role='key' if shadow else 'fill',
            position=[x,y,z],yaw=yaw,pitch=pitch,roll=0,color=list(tone),intensity=power,radius=radius,
            optimized_radius_cm=radius,outer_cone_degrees=angle,cast_shadows=shadow,falloff_exponent=6.7,
            max_draw_distance_cm=4200,fade_range_cm=700,source_radius=18,source_length=0.,
            volumetric_scattering_intensity=0.,indirect_lighting_intensity=.94))
    add('Structure',stem+'_Shell')
    add('Fittings',stem+'_Fit')
    pads=[]
    for j,(s,e,h) in enumerate([(152,A,0),(B,L-152,D)]):
        x=(s+e)//2
        # Footprint is asymmetric. Machines face across the main aisle. The inlet
        # and outlet stations alternate sides so a diagonal sight line stays open.
        sign=side*(-1 if j==0 else 1)
        span=W if j==0 else W-26
        machine=[[0,1],[1,0],[1,2],[2,0],[2,1]][k][j]
        if zone=='ecology' and k==2:machine=2
        if zone=='power' and k==1 and j==0:machine=2
        if zone=='medical' and k==3:machine=2
        if zone=='staff_living' and k==3:machine=2
        if zone=='treatment' and k==3:machine=2
        if zone=='freight' and k==3:machine=0
        # A front face points along local +Y. Match its foot to the finished slab.
        if k<2 or k==4 or j==k-2:
            add('Bay'+str(j),code+'_Plant'+str(machine),x,sign*(span-86),h,180 if sign==1 else 0)
        other=W-86 if j==0 else W
        add('Gauge'+str(j),'Instruments',x,-sign*(other-1),h+113,180 if sign==-1 else 0)
        # A raised visual identifier, offset clear of the protective bumper.
        add('Plate'+str(j),stem+'_Plate',x,-sign*(other-3),h+274,180 if sign==-1 else 0)
        add('Luminaire'+str(j),'CagedLight',x,sign*78,H-2,90 if k%2 else 0)
        spot('Pool'+str(j),x,sign*78,H-24,TONES[zone],4.32 if j==0 else 3.48,max(960,(H-h)*2.48),True,53)
        spot('Pilot'+str(j),x,-sign*(other-43),h+162,(1.,.24,.075),.86,340,False,42,-37,90 if sign==1 else -90)
        pads.extend([[x,-146,h],[x,146,h]])
    # An isolated cage throws a cross-light across the grade. No ambient volume lights.
    mid=(A+B)//2
    add('GradeCage','CagedLight',mid,-side*62,H-2,90)
    spot('Grade',mid,-side*62,H-25,(.67,.81,.90),2.84,max(920,(H-D*.5)*2.35),False,46)
    pads.append([mid,0,D*.5])
    anchors=[dict(role=role,position=pt) for role,pt in zip(['E_SpawnA','E_FlankA','E_SpawnB','E_FlankB','E_SpawnC'],pads)]
    anchors.extend([dict(role='E_EventProp',position=[(A+152)//2,-side*255,0]),dict(role='E_Elite',position=[(L-152+B)//2,0,D])])
    cells=[]
    for n,(a,b) in enumerate(zip([0,152,A,B,L-152],[152,A,B,L-152,L])):
        u,v=[(238,238),(W,W-86),(310+30*k,314+(k%2)*94),(W-26,W),(238,238)][n][::side]
        cells.append(dict(min=[a,-u-20,(0 if n<2 else min(0,D) if n==2 else D)-22],
                          max=[b,v+20,H+20]))
    bounds=dict(min=[0,min(x['min'][1] for x in cells),min(D,0)-22],max=[L,max(x['max'][1] for x in cells),H+20])
    post=dict(type='post_process',position=[L/2,0,(H+min(D,0))/2],yaw=0,
        extent=[L/2,W+20,(H-min(D,0))/2+20],priority=14,blend_radius=110,exposure_ev=.12,**grade(zone))
    ports=[dict(id='entry',position=[0,0,0],normal=[-1,0,0],width=300,height=280),
           dict(id='exit',position=[L,0,D],normal=[1,0,0],width=300,height=280)]
    m=dict(id=name,family_id=name,display_name=ZONES[zone][k+1],role='room',encounter_role='transfer',
        zone=zone,ports=ports,port_pairs=[[0,1]],cells=cells,parts=parts,lights=lights,props=[],runtime_actors=[post],
        anchors=anchors,walk_polyline=[[0,0,0],[A,0,0],[mid,0,D*.5],[B,0,D],[L,0,D]],
        selection=dict(chance_per_run=1,max_per_run=1),**bounds)
    m['runtime_assets']=sorted(set(refs(m)))
    return m
def build_layer(cat):
    kit=read(BATCH/'kit.json')
    imports=read(BATCH/'imports.json')
    materials={s.split('/')[-1].split('.')[0]:s for m in cat['modules'] for p in m['parts'] for s in p.get('materials',[]) if s}
    def part(zone,id,key,pos,yaw):
        row=imports[key];meta=kit[key]
        i=list(ZONES).index(zone)
        palette=dict(PALETTE,accent=ACCENT[i],wall=WALL[i],floor=FLOOR[i])
        overrides=[materials[palette[meta['slots'][j]]] for j in row['slots']]
        return dict(id='Blackout.'+id,mesh=row['asset'],position=pos,yaw=yaw,scale=[1,1,1],materials=overrides,
            collision=meta['solid'],affects_navigation=meta['solid'],cast_shadow=meta['solid'],fluid=False)
    interlocks={'FacilityEntrancePassage':part('power','EntryAir','SM_B9_EntryAir',[-149.6,-430,166],-90)}
    for core in cat['themed_routes']['routes']:
        zone=core['id']
        for i,room in enumerate(core['sequence']):
            m=next(x for x in cat['modules'] if x['id']==room)
            entry=m['ports'][0]
            x,y,z=entry['position'];nx,ny,_=entry['normal']
            # Enter from the service sleeve (+inward X). Mount on the left jamb
            # outside the whole shutter sweep and at the same level as this door.
            yaw=math.degrees(math.atan2(-ny,-nx))
            p=[x+90*nx-148*ny,y+90*ny+148*nx,z+138]
            interlocks[room]=part(zone,'Interlock',f'SM_B9_{ZONES[zone][0]}_Access{i+1}',p,yaw)
    return dict(revision=REV,interlocks=interlocks,components={r['source']:r for r in imports.values() if r.get('source')},
        transfers=[transfer(zone,k,part) for zone in ZONES for k in range(5)],surfaces={name:materials[name] for name in
        ['MI_R8P_PowerWallConcrete','MI_R8F_DiamondPlate','MI_R8I_StructuralSteel','MI_R8P_MachinedSteel','MI_R8P_PowerTerrazzo','MI_R8F_DockConcrete','MI_R8P_RubberCable','MI_R8F_GunmetalSteel']})
def apply(cat,layer=None):
    if cat.get('blackout_revision')==REV:return cat
    if layer is None:layer=read(HERE/'module_layer.json')
    cat=copy.deepcopy(cat)
    cat['blackout_revision']=REV
    cat['facility_flow']['joint_layout_version']=2
    cat['generator_version']=10
    rules=cat['themed_routes']
    rules.update(version=4,transition_placement='one_or_two_per_intra_zone_gap',intra_zone_transitions=[1,2])
    zone_by_id={};titles=dict(TITLES);lords=set()
    for core in rules['routes']:
        z=core['id']
        core['transfer_rooms']=[title(z,k) for k in range(5)]
        for j,key in enumerate(core['sequence']):
            zone_by_id[key]=z;titles[key]=ROOMS[z][j]
        lords.add(core['sequence'][-1])
    for m in cat['modules']:
        key=m['id'];zone=zone_by_id.get(key,'common')
        if key in titles:m['display_name']=titles[key]
        if key in lords:m['encounter_role']='zone_lord'
        elif key in zone_by_id:m['encounter_role']='zone_combat'
        keylight(m,zone,key in lords or key=='BossPumpHall')
        if key in layer['interlocks']:
            m['parts'].append(layer['interlocks'][key])
        if key=='FacilityEntrancePassage':
            m['lights'].append(dict(id='R9_AirReturn',position=[-126,-474,145],type='spot',role='fill',
                color=[1.,.30,.085],intensity=.64,falloff_exponent=7.6,radius=277,optimized_radius_cm=277,
                pitch=-54,yaw=6,roll=0,outer_cone_degrees=43,cast_shadows=False,source_radius=8,source_length=0.,
                max_draw_distance_cm=2600,fade_range_cm=560,volumetric_scattering_intensity=0.,indirect_lighting_intensity=.65))
        replaced=set()
        for p in m['parts']:
            path=p['mesh'].split('.')[0]
            if path in layer['components'] and 'surface_mesh_variants' not in p and not p.get('fluid'):
                row=layer['components'][path]
                replaced.add(p['mesh']);p['mesh']=row['asset']
                old=p['materials']
                p['materials']=[old[i] or '' if i<len(old) else '' for i in row['slots']]
            # Give legacy concrete/steel elements the same 4K maps as the later six wings.
            for j,s in enumerate(p.get('materials',[])):
                if not s:continue
                slot=s.rsplit('/',1)[-1].lower()
                if 'mi_r8' in slot or 'mi_r6' in slot:continue
                if not any(w in slot for w in ('aged','smineral','smetal','baresteel','paintedsteel','concrete','castiron','rubber')):continue
                target=None
                if 'rubber' in slot:target='MI_R8P_RubberCable'
                elif 'diamond' in slot or 'checker' in slot:target='MI_R8F_DiamondPlate'
                elif 'pipe' in slot or 'baresteel' in slot:target='MI_R8P_MachinedSteel'
                elif 'iron' in slot:target='MI_R8F_GunmetalSteel'
                elif 'steel' in slot:target='MI_R8I_StructuralSteel'
                elif 'wall' in slot and 'tile' not in slot:target='MI_R8P_PowerWallConcrete'
                elif 'terrazzo' in slot:target='MI_R8P_PowerTerrazzo'
                elif 'concrete' in slot and 'rubble' not in slot:target='MI_R8F_DockConcrete'
                if target:p['materials'][j]=layer['surfaces'][target]
        m['runtime_assets']=sorted((set(m.get('runtime_assets',[]))-replaced)|set(refs(m)))
    for m in layer['transfers']:
        cat['modules'].append(m);cat['room_ids'].append(m['id'])
    return cat
