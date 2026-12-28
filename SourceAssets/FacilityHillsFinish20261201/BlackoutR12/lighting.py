"""Transfer-room lighting layer. Local centimetres, UE +X forward. No changes to PP or gameplay."""
import copy,math
# Overhead, reflected task light, warning/identification area and profile height
# of the active working surfaces on each of the three equipment models.
PROFILES={
    'MED':((.62,.87,1.),(.77,.95,1.),(1.,.54,.29),(132,143,105),1.00),
    'CFS':((.73,.80,1.),(1.,.85,.63),(.66,.83,1.),(95,115,129),1.11),
    'ASH':((1.,.58,.31),(1.,.78,.51),(.53,.73,.88),(117,104,90),1.09),
    'DOR':((1.,.78,.57),(.96,.86,.71),(.58,.81,.89),(124,133,131),.96),
    'BIO':((.52,.86,.78),(.68,1.,.84),(1.,.62,.34),(122,126,133),1.07),
    'PWR':((.52,.73,1.),(.75,.87,1.),(1.,.54,.22),(158,145,132),1.15),
}
def aim(old,tag,pos,target,rgb,power,radius,cone,k,source,shadow=False):
    x,y,z=[b-a for a,b in zip(pos,target)]
    out=copy.deepcopy(old)
    out.update(id=old['id'].split('.')[0]+'.'+tag,type='spot',role='key' if shadow else 'fill',
        position=[round(a,2) for a in pos],yaw=round(math.degrees(math.atan2(y,x)),3),
        pitch=round(math.degrees(math.atan2(z,math.hypot(x,y))),3),roll=0,
        color=list(rgb),intensity=round(power,3),radius=round(radius,1),optimized_radius_cm=round(radius,1),
        outer_cone_degrees=cone,cast_shadows=shadow,source_radius=source,source_length=0.,
        max_draw_distance_cm=3400 if shadow else 2750,fade_range_cm=600 if shadow else 525,
        indirect_lighting_intensity=.88 if shadow else .57,volumetric_scattering_intensity=0.,
        falloff_exponent=k)
    return out
def relight(room):
    key=room['id'];zone=key.split('_')[1];kind=int(key[-1])
    top,work,dial,heights,metal=PROFILES[zone]
    parts={part['id'].split('.')[-1]:part for part in room['parts']}
    prev={light['id'].split('.')[-1]:light for light in room['lights']}
    new=[]
    for i in range(2):
        j=str(i); end=1 if i==0 else -1
        fixture=parts['Luminaire'+j]['position']
        x,y,zc=fixture
        z=room['ports'][i]['position'][2]
        gauge=parts['Gauge'+j]['position']
        plate=parts['Plate'+j]['position']
        s=-1 if gauge[1]>0 else 1
        bay=parts.get('Bay'+j)
        # Angle the existing shadow casters under the cages, above the visible work
        # plane. The beam crosses the walking lane and picks up shoulders and pipes.
        task_y=bay['position'][1] if bay else s*(abs(gauge[1])+80)
        high=zc-z-32
        target_y=task_y*.50 if bay else s*102
        rad=min(1390,max(886,2.33*math.hypot(high-32,target_y-y)))
        keypower=(6.25 if i==0 else 5.65)*(.93 if kind==3 else 1.0)*metal
        new.append(aim(prev['Pool'+j],'Pool'+j,(x,y,zc-32),(x+end*62,target_y,z+52),
                       top,keypower,rad,63,6.6,23,True))
        # Existing indicator was aimed away from its dial. Rake down the face
        # from the aisle side instead; keep clear of the pipe rack and beam.
        gx,gy,gz=gauge
        source_z=min(zc-84,z+303)
        new.append(aim(prev['Pilot'+j],'Pilot'+j,(gx+end*66,gy+s*186,source_z),
                       (gx,gy+s*12,.65*gz+.35*plate[2]),dial,3.4 if bay else 3.95,582,46,7.1,16))
        if not bay:continue
        bx,by,bz=bay['position']
        model=int(bay['mesh'].split('.')[-1][-1])
        # A short, asymmetric wash from the front quarter reveals valves, brushed
        # metal and cabinet embossing without a large light touching the next room.
        # Keep the shoulder of the cone on the housing, not the floor behind it.
        rise=heights[model]
        offset=(86 if kind!=3 else 62)*end
        reach=249 if kind in (1,2) else 231
        height=min(rise+122,zc-bz-77)
        power=(6.8,6.35,7.05)[model]*metal*(1. if not i or kind in (3,4) else .93)
        new.append(aim(prev['Pool'+j],'Task'+j,(bx+offset,by-s*reach,bz+height),
            (bx-16*end,by-s*42,bz+rise),work,power,725 if kind in (1,2) else 685,53,7.2,25))
    # Pool on the slope is measured from its midpoint, not either landing.
    x,y,ceiling=parts['GradeCage']['position']
    rise=room['ports'][1]['position'][2]
    depth=ceiling-38-rise*.5
    cool=tuple(round(.46*a+.54*b,3) for a,b in zip(top,(.59,.75,.93)))
    new.append(aim(prev['Grade'],'Grade',(x,y,ceiling-38),(x+rise*.59,-y*.33,rise*.5),
        cool,4.75 if rise else 3.78,2.39*depth,53,6.8,21))
    return new
def apply(catalog):
    out=copy.deepcopy(catalog)
    seen=set()
    for m in out['modules']:
        key=m['id']
        if not key.startswith('B9_'):continue
        if key in seen:raise ValueError(key)
        seen.add(key)
        m['lights']=relight(m)
    if seen!={f'B9_{code}_{i}' for code in PROFILES for i in range(1,6)}:raise ValueError('Unexpected transfer roster')
    return out
