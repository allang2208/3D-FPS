"""Install the approved two-hand take. Save new packages first and the existing effect set last."""
from pathlib import Path
import os,json,hashlib,math
import unreal as u

BASE='/Game/Monsters/HandBrain'
DEST=BASE+'/GripR9'
BATCH=Path('F:/FPSGAMEData/ArtProduction/HandBrain/R9Live_20261226')
TRACKS=Path('F:/FPSGAMEData/ArtProduction/HandBrain/ThroatR8_20261226/finger-tracks.json')
V=u.Vector
R=u.Rotator
lib=u.EditorAssetLibrary
def msg(s):u.log('HB9LIVE '+s)
def setp(obj,**kw):
    for k,v in kw.items():obj.set_editor_property(k,v)
    return obj
def load(p):
    a=u.load_asset(p)
    if not a:raise RuntimeError(p)
    return a
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
frames=json.loads((BATCH/'frames.json').read_text())
if frames['rate']!=120:raise RuntimeError('Sample rate')
bp=load(BASE+'/BP_HandBrain')
style=u.get_default_object(bp.generated_class()).get_editor_property('spectral_assets')
if not style or style.get_path_name()!=BASE+'/SealR5/DA_HB5_ThousandHands.DA_HB5_ThousandHands':
    raise RuntimeError('Unexpected live effect set')
if not hasattr(u,'HandBrainEyeFrame'):raise RuntimeError('Need current editor module')
if not lib.does_directory_exist(DEST):lib.make_directory(DEST)
work=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir()))
path=work/'Monsters/HandBrain/SealR5/DA_HB5_ThousandHands.uasset'
backup=BATCH/'Before/Content/Monsters/HandBrain/SealR5/DA_HB5_ThousandHands.uasset'
before=digest(path)
reportfile=BATCH/'install.json'
prior=json.loads(reportfile.read_text()) if reportfile.exists() else {}
if before not in (digest(backup),prior.get('live_hash')):
    raise RuntimeError('Effect set changed after backup')
report=dict(complete=False,prior_hash=digest(backup),saved=[],recipe=frames['sources'],
    tracks=digest(TRACKS),motion=digest(BATCH/'frames.json'))
preserve=['hand','curl','apparition','pulse','wind','dust','chip','plane','pebble']
report['retained']={k:style.get_editor_property(k).get_path_name() for k in preserve}
def save(asset):
    if not lib.save_loaded_asset(asset,False):raise RuntimeError('Cannot save '+asset.get_path_name())
    report['saved'].append(asset.get_path_name())
    msg('SAVED '+asset.get_path_name())

def grip_sequence():
    # Rebuild the in-memory sequence from the retained local tracks.
    data=json.loads(TRACKS.read_text())
    mesh=style.get_editor_property('hand')
    if data['mesh']!=mesh.get_path_name():raise RuntimeError('Different skeleton source')
    factory=u.AnimSequenceFactory()
    setp(factory,target_skeleton=mesh.get_editor_property('skeleton'))
    clip=u.AssetToolsHelpers.get_asset_tools().create_asset('A_HB9_ViewGrip',DEST,u.AnimSequence,factory)
    ctrl=clip.get_editor_property('controller')
    tracks=data['transforms']
    root=next(iter(tracks))
    for bootstrap in (True,False):
        n=5 if bootstrap else len(tracks[root]['rotations_xyzw'])
        ctrl.open_bracket('Align hand sequence' if bootstrap else 'R8 finger tracks',False)
        try:
            ctrl.set_frame_rate(u.FrameRate(data['hz'],1),False)
            ctrl.set_number_of_frames(u.FrameNumber(n-1),False)
            for b,tr in tracks.items():
                if bootstrap and b!=root:continue
                if bootstrap or b!=root:ctrl.add_bone_curve(b,False)
                keys=[]
                prev=None
                for q in tr['rotations_xyzw'][:n]:
                    if prev and sum(x*y for x,y in zip(prev,q))<0:q=[-v for v in q]
                    keys.append(u.Quat(*q))
                    prev=q
                if not ctrl.set_bone_track_keys(b,[V(*tr['translation'])]*n,keys,[V(*tr['scale'])]*n,False):
                    raise RuntimeError(b)
        finally:ctrl.close_bracket(False)
        if hasattr(u,'WeaponAnimationAuthoring'):u.WeaponAnimationAuthoring.finalize_authored_animation(clip)
    return clip

def build_spectre():
    edit=u.MaterialEditingLibrary
    tools=u.AssetToolsHelpers.get_asset_tools()
    mat=tools.create_asset('M_HB9_ViewGrip',DEST,u.Material,u.MaterialFactoryNew())
    setp(mat,blend_mode=u.BlendMode.BLEND_TRANSLUCENT,shading_model=u.MaterialShadingModel.MSM_UNLIT,
         two_sided=True,disable_depth_test=True,enable_responsive_aa=True,output_translucent_velocity=False,
         allow_front_layer_translucency=False,translucency_pass=u.MaterialTranslucencyPass.MTP_BEFORE_DOF)
    edit.set_base_material_usage(mat,u.MaterialUsage.MATUSAGE_SKELETAL_MESH,True)
    def node(cls,x,y,**kw):
        it=edit.create_material_expression(mat,cls,x,y)
        setp(it,**kw)
        return it
    def scalar(name,y,default):
        return node(u.MaterialExpressionScalarParameter,-1110,y,parameter_name=name,default_value=default)
    def wire(name,w,y,code,inputs):
        pins=[]
        for k in inputs:
            pin=u.CustomInput()
            setp(pin,input_name=k)
            pins.append(pin)
        c=node(u.MaterialExpressionCustom,-530,y,description='Throat '+name,inputs=pins,code=code,
               output_type=getattr(u.CustomMaterialOutputType,'CMOT_FLOAT'+str(w)))
        for k,v in inputs.items():
            if not edit.connect_material_expressions(v,'',c,k):raise RuntimeError(k)
        if not edit.connect_material_property(c,'',getattr(u.MaterialProperty,'MP_'+name)):raise RuntimeError(name)
    # The source mesh stops at the carpal cut. Extend only its proximal
    # rings towards the offscreen shoulder. Never displace the palm or digits.
    wire('WORLD_POSITION_OFFSET',3,630,"""
float t=saturate((19.-Rest.z)/18.);
return Shoulder.xyz*(t*t);
""",dict(Rest=node(u.MaterialExpressionPreSkinnedPosition,-1150,875),
        Shoulder=node(u.MaterialExpressionVectorParameter,-1150,1030,parameter_name='Sleeve',default_value=u.LinearColor(0.,0.,0.,0.))))
    channels=dict(Uv0=node(u.MaterialExpressionTextureCoordinate,-1110,-610),
        Skin=node(u.MaterialExpressionTextureSampleParameter2D,-1110,-490,parameter_name='Tissue',
            texture=load('/Game/Monsters/FleshHand/Textures/T_FleshHand_BaseColor'),sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR),
        Nrm=node(u.MaterialExpressionPixelNormalWS,-1110,-175),ToEye=node(u.MaterialExpressionCameraVectorWS,-1110,-55),
        Strength=scalar('Alpha',90,1.),Glow=scalar('Flash',255,0.),Seconds=scalar('TimeView',410,0.),
        FaceSign=node(u.MaterialExpressionTwoSidedSign,-1110,575),HandSign=scalar('Handedness',720,1.))
    shade="""
float3 n=normalize(Nrm)*FaceSign;
float facing=saturate(abs(dot(n,normalize(ToEye))));
float rim=pow(1.0-facing,2.7);
float side=saturate(.5+dot(n,float3(.16,-.035,.46)));
float flesh=dot(Skin.rgb,float3(.29,.6,.11));
float tissue=saturate((flesh-.037)*7.75);
float3 s=sin(float3(Uv0.x*40+sin(Uv0.y*23),Uv0.y*28+Uv0.x*9,61*(Uv0.x-Uv0.y))+Seconds*float3(1.2,-1.35,.6));
float thread=sin(94.*Uv0.x+3.6*s.y+2.4*s.x+Uv0.y*14.+.5*s.z);
float inner=pow(saturate(1.-tissue),3.);
float fibre=pow(saturate(1.-abs(thread)*4.),2.)*inner;
float live=.5+.5*sin(Seconds*8.+s.x*2.+Uv0.y*13.);
float smoke=saturate(.47+.24*s.x+.15*s.y+.07*s.z+.17*live);
"""
    wire('EMISSIVE_COLOR',3,-250,shade+"""
float3 base=lerp(float3(.009,.0005,.0025),float3(.56,.026,.019),tissue*tissue*(.21+.79*side));
float3 hot=lerp(float3(2.25,.066,.018),float3(5.8,.69,.115),Glow);
float outline=rim*(.41+.76*smoke)+.44*fibre+inner*(.1+.1*live);
float edge=1.-abs(Strength*1.45-smoke-.2)*7.;
return base+hot*(outline+.19*saturate(edge))+Glow*(.3+.8*side)*float3(.31,.012,.009);
""",channels)
    wire('OPACITY',1,165,shade+"""
// TwoSidedSign already accounts for the mirrored component in this pass.
// Keep the positive surface on BOTH hands. Negative selects the nail side.
if (FaceSign*HandSign<0.) return 0.;
float appear=smoothstep(smoke*.49,smoke*.49+.49,Strength);
return saturate(appear*(.70+.24*smoke+.46*rim+.18*Glow+.09*inner)+.08*Strength);
""",channels)
    edit.recompile_material(mat)
    return mat

def pose(p,side):
    # The same MakeRotFromZY basis as R8/choke.py. Per-side reflection
    # is applied exactly once in runtime component scale.
    x,y,z=p['offset']
    # R9 stores lateral distance as a magnitude on both hands.
    y*=side
    a,b,c=map(math.radians,p['angles'])
    finger=V(math.cos(a)*math.cos(b),-side*math.sin(a)*math.cos(b),math.sin(b))
    back=V(math.sin(a),side*math.cos(a),0.)*math.cos(c)+V(-math.cos(a)*math.sin(b),side*math.sin(a)*math.sin(b),math.cos(b))*math.sin(c)
    rot=u.MathLibrary.make_rot_from_zy(finger,back)
    return setp(u.HandBrainEyePose(),offset=V(x,y,z),angles=rot,curl=p['curl'],alpha=p['alpha'],flash=p['flash'])

def frame(f):
    left,right=pose(f['poses'][0],-1.),pose(f['poses'][1],1.)
    if left.get_editor_property('offset').y>=0. or right.get_editor_property('offset').y<=0.:
        raise RuntimeError('Bad camera-local hand side')
    return setp(u.HandBrainEyeFrame(),left=left,right=right,pull=V(*f['pull']),tilt=R(*f['tilt']),
        vertical_fov=f['vertical_fov'],shade=f['shade'],kick=f['kick'])

data={k:[frame(f) for f in frames[k]] for k in ('grip_frames','escape_frames')}
if any(len(v)!=257 for v in data.values()):raise RuntimeError('Frame count')
clip_path=DEST+'/A_HB9_ViewGrip'
mat_path=DEST+'/M_HB9_ViewGrip'
if lib.does_asset_exist(clip_path):
    clip=load(clip_path)
else:
    clip=grip_sequence()
    save(clip)
if abs(clip.get_play_length()-1.)>.001 or clip.get_editor_property('skeleton')!=style.get_editor_property('hand').get_editor_property('skeleton'):
    raise RuntimeError('Incompatible grip sequence')
if lib.does_asset_exist(mat_path):
    mat=load(mat_path)
else:
    mat=build_spectre()
    save(mat)
if before!=digest(path):raise RuntimeError('Effect set changed while authoring')
style.modify()
setp(style,view_grip=clip,fingers=mat,**data)
for k,v in report['retained'].items():
    if style.get_editor_property(k).get_path_name()!=v:raise RuntimeError(k)
save(style)
report.update(complete=True,live_hash=digest(path),grip=clip.get_path_name(),material=mat.get_path_name())
reportfile.write_text(json.dumps(report,indent=2))
msg('BOUND '+report['live_hash'])
