"""V15 material-only pass on the installed V14 mesh. Run after step17 on rebuild.
No mesh import, world-position offsets, extra lights, or changes to the pulse clock.
"""
from pathlib import Path
import gc, json, runpy
import unreal as u

tools=runpy.run_path(str(Path(__file__).with_name('step2_import_heavy_hydraulic_ue.py')))
base=tools['HH_GAME']+'/Materials/M_HK416_HeavyHydraulic_'
out=tools['PROD'].parent/'V15_GoldGlow_20261215'
L,E=tools['L'],tools['E']
wire=tools['wire']
common="""
    // Use the existing atlas in linear space. Gold paint stays distinct from
    // the dark amber windows and the nearly neutral machined hardware.
    float goldMask = smoothstep(.11,.32,AlloyRGB.r-AlloyRGB.b)
                   * smoothstep(.035,.145,AlloyRGB.g-AlloyRGB.b);
    float grazing = 1.0 - saturate(abs(dot(SurfaceWS,EyeWS)));
    float rolledEdge = grazing*grazing;
    float pressure = saturate(Pulse.r);
    float kick = saturate(Pulse.b);
    float atten = saturate(Dim);
    float3 goldHue = lerp(float3(1.,.435,.035),float3(1.,.61,.080),pressure);
    float envelope = (1.0 + .56*pressure + .65*kick) * atten * max(0.,GoldGlow);
"""
piston="""
    // The two top markers and four side markers share blue ink. Keep a
    // saturated amber core at rest and a brief warmer-white edge on impact.
    float band = saturate(Ink);
    float3 coreHue = lerp(goldHue,float3(1.,.74,.185),.45*kick);
    float core = band * (5.8 + 4.6*pressure + 5.4*kick) * atten * max(0.,GoldGlow);
    // A=1 is the sleeve pack, which also includes black seals and silver caps.
    float brass = smoothstep(.90,.99,Id) * goldMask * (1.-band);
    float shell = brass * (.38 + 1.70*rolledEdge) * envelope;
    return coreHue*core + goldHue*shell;
"""
armor="""
    // Keep the original six independent gauge segments and their sweep.
    float bar = round(Id*8.);
    float activeBar = step(.5,bar)*step(bar,pressure*6.+.2);
    float sweep = saturate(1.-abs(Pulse.g*7.-bar)*.8);
    float3 amber = lerp(float3(1.,.19,.018),float3(1.,.58,.085),pressure);
    float brightness = activeBar * (1.15+pressure*1.65+Pulse.b*(1.25+sweep*3.));
    float3 gauge = amber*Ink*brightness*Dim;
    float plate = (1.-saturate(Ink)) * goldMask * (.105+.82*rolledEdge) * envelope;
    return gauge+goldHue*plate;
"""

def set_emission(mat,body):
    nodes=list(L.get_material_expressions(mat))
    light=L.get_material_property_input_node(mat,u.MaterialProperty.MP_EMISSIVE_COLOR)
    if not isinstance(light,u.MaterialExpressionCustom):
        raise RuntimeError('Expected the hydraulic pulse graph in '+mat.get_name())
    names=[str(x.get_editor_property('input_name')) for x in light.get_editor_property('inputs')]
    if names[:4]!=['Pulse','Dim','Ink','Id']:
        raise RuntimeError('Unknown pulse pins: '+repr(names))
    def param(t,key):
        return next((n for n in nodes if isinstance(n,t) and str(n.get_editor_property('parameter_name'))==key),None)
    def node(t,y):
        found=next((n for n in nodes if isinstance(n,t)),None)
        return found if found is not None else L.create_material_expression(mat,t,-570,y)
    source=next(n for n in nodes if isinstance(n,u.MaterialExpressionTextureSample)
        and n.texture and n.texture.get_name()=='T_HK416_HeavyHydraulic_BC')
    vertex=next(n for n in nodes if isinstance(n,u.MaterialExpressionVertexColor))
    pulse=param(u.MaterialExpressionVectorParameter,'HydraulicPulse')
    gain=param(u.MaterialExpressionScalarParameter,'GoldGlow')
    if gain is None:
        gain=L.create_material_expression(mat,u.MaterialExpressionScalarParameter,-560,1410)
        gain.set_editor_property('parameter_name','GoldGlow')
    gain.set_editor_property('default_value',1.)
    pins=[('Pulse',pulse,''),('Dim',pulse,'A'),('Ink',vertex,'B'),('Id',vertex,'A'),
          ('AlloyRGB',source,'RGB'),('SurfaceWS',node(u.MaterialExpressionPixelNormalWS,1100),''),
          ('EyeWS',node(u.MaterialExpressionCameraVectorWS,1250),''),('GoldGlow',gain,'')]
    light.set_editor_property('code',common+body)
    light.set_editor_property('inputs',[tools['make_custom_input'](k) for k,n,pin in pins])
    for name,n,pin in pins: wire(n,pin,light,name)
    errors=L.recompile_material(mat)
    if errors: raise RuntimeError(str(errors))
    E.set_metadata_tag(mat,'HeavyHydraulic.Glow','V15_GoldGlow')
    u.log('HH15_EMISSION '+mat.get_name())

def publish():
    if Path(u.Paths.project_dir()).resolve()!=Path(__file__).resolve().parents[2]:
        raise RuntimeError('Wrong project')
    editor=u.get_editor_subsystem(u.UnrealEditorSubsystem)
    if editor and editor.get_game_world():raise RuntimeError('Preserve active PIE')
    paths=[base+'Pistons',base+'Armor']
    dirty={p.get_path_name() for p in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()}
    if dirty.intersection(paths): raise RuntimeError('Unsaved target package, preserve editor state')
    mats=[u.load_asset(p) for p in paths]
    for mat,body in zip(mats,(piston,armor)):set_emission(mat,body)
    if not u.EditorLoadingAndSavingUtils.save_packages([m.get_outermost() for m in mats],False):
        raise RuntimeError('Could not save hydraulic materials')
    out.mkdir(exist_ok=True,parents=True)
    (out/'glow_receipt.json').write_text(json.dumps(dict(materials=paths,source='V14',gain=1.,
        marker_emission=dict(idle=5.8,full_pressure=10.4,peak=15.8),control='HydraulicPulse',ads=.62),indent=2),encoding='utf-8')
    u.log('HH15_SAVED '+','.join(paths))
if __name__=='__main__':
    try: publish()
    finally: gc.collect()
