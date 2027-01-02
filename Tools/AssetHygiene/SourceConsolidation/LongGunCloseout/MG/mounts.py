"""Export editable per-host bases, in the exact coordinate system of each runtime function."""
from pathlib import Path
import sys,re,json
import numpy as np
from scipy.spatial.transform import Rotation

g=sys.argv[1]
family,id_,asset={'MG01':('M249','ue_m249','M249WeaponAssets'),
                  'MG02':('PKM','ue_pkm_lowpoly','PKMLowpolyWeaponAssets'),
                  'MG03':('LMG201','ue_lmg201','LMG201WeaponAssets')}[g]
def source(n):return (Path('Source/FPSGAME/Weapons')/n).read_text(encoding='utf-8-sig')
def capture(p,s):
    m=re.search(p,s,flags=re.S)
    if not m:raise ValueError(p)
    return m[1]
def xyz(v):return np.array([float(x.strip().rstrip('f')) for x in v.split(',')])
def matrix(rotation,translation,scale=1.):
    a=np.eye(4)
    a[:3,:3]=rotation*scale
    a[:3,3]=translation
    return a.tolist()
def ry(radians):return Rotation.from_rotvec([0,radians,0]).as_matrix()
ugr=source('RearGripStandardSRGI1.cpp')
v=xyz(capture(asset+r'::Matches\(Host\)\)\s*\{\s*Out.bDirectUGR2 = true;\s*Out.GripMountLocalCM = MakeMount\((.*?)\)',ugr))
bp=source('UnifiedBipod201Assets.h')
base=xyz(capture(r'FVector HingeCm\((.*?)\)',bp))
rot=np.eye(3)
target=base
if g!='MG03':
    branch=capture(asset+r'::Matches\(Rifle\)\)\s*\{([^}]+)\}',bp.split('// Standard Manny')[1])
    target=xyz(capture(r'TargetHinge = FVector\((.*?)\)',branch))
    if 'bCounterCant5Deg = true' in branch:
        y,x=xyz(capture(r'FMath::Atan2\((.*?)\)',bp))
        rot=ry(np.arctan2(y,x))
bp_mount=matrix(rot,rot@(target-base)*.01,.01)
motion=source(family+'MW19Assets.h')
clips=re.findall(r'TEXT\("([^"]+)"\)',motion.split('AllClipNames()')[1].split('};')[0])
if not clips:raise ValueError('Unexpected motion bank')
fit=dict(family=id_,host='WPN_root',convention='column vectors, double precision, row-major [R*S | T]',
         direct_UGR2_local_cm=matrix(Rotation.from_quat(v[3:7]).as_matrix(),v[:3],v[7:]),
         bipod_asset_cm_to_root=bp_mount,bipod_upright_hinge_cm=target.tolist(),
         bipod_root_hinge=(np.asarray(bp_mount)@np.r_[base,1])[:3].tolist(),
         motion_bank=capture(r'Root = TEXT\("([^"]+)"\)',motion),clips=clips)
tactical=source('TacticalDeviceComponent.cpp')
# Preserve both time domains. The runtime can further rescale these curves for
# clip length and reload perks. The curve exported here is the neutral 1x clock.
clock=source('LMGBoxReloadTiming.h')
profile={'MG01':'M249Box','MG02':'PKM','MG03':'LMG201Cloth'}[g]
fit['box_clock']={}
from scipy.interpolate import CubicHermiteSpline
for key in ('reload','reload_empty'):
    name=profile+('Empty' if key.endswith('_empty') and g!='MG02' else '')
    if g=='MG02':
        rules=source('PKMReloadTiming.h')
        end=float(capture(r'BaseDuration = ([\d.]+)f;',rules))
        frames,rate=re.search(r' Duration = ([\d.]+)f / ([\d.]+)f;',rules).groups()
        length=float(frames)/float(rate)
        knots=np.array([[0,0,length/end],[end,length,length/end]])
    else:
        curve=capture(name+r'Knots\[\] = \{(.*?)\};',clock)
        knots=np.array([xyz(x) for x in re.findall(r'\{([^}]+)\}',curve)])
    t,s,d=knots.T
    at=np.arange(round(t[-1]*60)+1)/60
    samples=CubicHermiteSpline(t,s,d)(at)
    np.savetxt('box_'+key+'.csv',np.c_[at,samples],delimiter=',',header='runtime_seconds,source_seconds',comments='',fmt='%.10f')
    fit['box_clock'][key]=dict(profile=name,samples=len(at),knots=knots.tolist())
if g=='MG01':
    d=json.loads(Path('FData/ArtProduction/SourceAssets/Weapons/M249TacticalSeat_20261227/Game_R1/rail.json').read_text())
    seat=source('M249TacticalSeat.cpp')
    crown=xyz(capture(r'CrownMM\((.*?)\)',seat))
    if list(crown)!=d['origin_mm']:raise ValueError('Crown mismatch')
    correction=ry(np.deg2rad(float(capture(r'DegreesToRadians\((.*?)\)',seat))))
    orient=correction@ry(np.pi)
    center=correction@d['device_mm']
    fit['right_rail']=matrix(correction,correction@crown*.001,.01)
    fit['right_devices']={}
    for n,pos in d['devices'].items():
        if tuple(pos) not in [tuple(xyz(z)) for z in re.findall(r'FVector\(([^()]+)\)',seat.split('OriginMM=')[1].split(';')[0])]:
            raise ValueError(n)
        fit['right_devices'][n]=matrix(orient,(center-orient@pos)*.001,.01)
    fit['optic_bone']='PKM_Cover'
    fit['optic_calibration']='SourceAssets/M249Orpind20261107/Repair12/optic_recipe.json'
    fit['rail_enabled_for']=capture(r'NeedsRail.*?Key==TEXT\("([^"]+)"',source('M249OpticAssets.h'))
    # M249 Repair12 is the author baseline. The current Picatinny variants
    # supersede two old mounts. Keep both corrections at C++ output precision.
    old=json.loads(Path(fit['optic_calibration']).read_text())
    rows=old['assets']
    from decimal import Decimal
    lp=rows['lpvo_1_6x']['mount']
    delta=['-0.0001088870','-0.0000177276','0.0012451224']
    lp['position']=[float(Decimal(f'{x:.10f}')+Decimal(y)) for x,y in zip(lp['position'],delta,strict=True)]
    rows['eoth_holographic']['mount']=rows['thermal_scope']['mount'].copy()
    fit['lpvo_cover_local_delta']=delta
    fit['eoth_axis_from']='thermal_scope'
    fit['optic_local']={}
    header=Path('Source/FPSGAME/Weapons/M249OpticCoordinates.h')
    code=header.read_text()
    for key,v in rows.items():
        if 'mount' not in v:continue
        m=v['mount']
        fit['optic_local'][key]=matrix(Rotation.from_quat(m['rotation_xyzw']).as_matrix(),m['position'],m['scale'])
        v['seat']=key==fit['rail_enabled_for']
        if key in ('lpvo_1_6x','eoth_holographic'):
            for k in ('foot_plane_cm','source_foot_span_cm','source_anchor_x_cm','target'):
                v.pop(k,None)
            v['mesh_policy']='M249OpticAssets::MeshPath'
            code,count=re.subn(r'(if\(Key==TEXT\("'+key+r'"\)\)return .*?FVector\()[^)]*',
                lambda b:b[1]+','.join(f'{x:.10f}' for x in m['position']),code)
            if count!=1:raise ValueError(key)
    header.write_text(code)
    Path('current_optics.json').write_text(json.dumps(dict(mounts=fit['optic_local'],bone=fit['optic_bone'],rail=fit['rail_enabled_for']),indent=2))
else:
    mount=source('PKMAttachments.h') if g=='MG02' else source('LMG201WeaponAssets.h')
    fit['muzzle_parent_translation']=xyz(capture(r'MuzzleMount\((.*?)\)',mount)).tolist()
    axes=Rotation.from_rotvec([0,0,np.pi/2]).as_matrix()
    seats=xyz(capture(r'(?:GunY|Along)=Variant==TEXT\("lpvo_1_6x"\)\?([^;]+);',mount).replace(':Variant==TEXT("prism_scope_2x")?',',').replace(':',','))
    if g=='MG02':
        fit['reload_folder']=capture(r'ReloadAnimationRoot = TEXT\("([^"]+)"',motion)
        fit['inspection_folder']=capture(r'InspectAnimationRoot = TEXT\("([^"]+)"',motion)
        fit['reload_sound_folder']=capture(r'ReloadRoot = TEXT\("([^"]+)"',motion)
        fit['optic_bone']='PKM_Cover'
        pivot=xyz(capture(r'Family==TEXT\("PKM"\)\)Pivot=FVector\((.*?)\)',tactical))
        fit['tactical_seats']=['PKM_1','PKM_2']
        if not all(('TEXT("'+n+'")') in source('RedLaserSeats.inl') for n in fit['tactical_seats']):raise ValueError('PKM seats')
        fit['tactical_primary_secondary']=[matrix(ry(a),(pivot-ry(a)@pivot)*.01,.01) for a in (0,np.pi)]
        if 'FVector(0.,-(GunY+.021),.0444)' not in mount:raise ValueError('Cover')
        def offset(x):return [0.,-(x+.021),.0444]
    else:
        fit['optic_bone']='WPN_root'
        if 'FVector(.0008,Along,.082)' not in mount:raise ValueError('Root')
        def offset(x):return [.0008,x,.082]
        seat=xyz(capture(r'FTransform LMG201TacticalMount.*?FVector\((.*?)\)',tactical))
        fit['tactical_primary_secondary']=[matrix(ry(a),seat,.01) for a in (0,np.pi)]
        offsets=source('RailLockOffsets.inl')
        fit['tactical_devices']={}
        for slot,a in ((1,0.),(2,np.pi)):
            for kind in ('RL','BL','FL','SD'):
                suffix='BL' if kind=='SD' else kind
                local=xyz(capture(r'SM_Direct_LMG201_0_'+str(slot)+'_'+suffix+r'"\), FVector\((.*?)\)',offsets))
                fit['tactical_devices'][str(slot)+'_'+kind]=matrix(ry(a),seat+ry(a)@local*.001,.01)
        rev=Path('SourceAssets/PKMLowpoly20260922/ArmHinge55')
        def previous(n):return json.loads((rev/n).read_text())
        keys=set(previous('inputs.json')['excluded_retired'])
        if len(keys)!=20 or keys!=set(previous('retired_restore.json')) or keys&set(previous('delivery.json')['saved']):
            raise ValueError('Changed A-02')
        old=json.loads(Path('SourceAssets/ProductionMasters_20261228/SourceRetirement13/LMG.json').read_text())
        fit['prior_A02']=dict(batch=old['batch'],already_excluded=len(keys),charge_this_batch=0)
    fit['optic_local']={n:matrix(axes,offset(x),.01) for n,x in zip(('lpvo_1_6x','prism_scope_2x','default'),seats,strict=True)}
Path('mounts.json').write_text(json.dumps(fit,indent=2))
