"""V16. Author the time envelope only on the private white-steam Niagara system.
Use directly for existing assets, or call configure() during a fresh V12 import.
"""
import gc, json
from pathlib import Path
import unreal as u

ROOT = Path(__file__).resolve().parents[2]
OUT = Path("F:/FPSGAMEData/ArtProduction/HK416HeavyHydraulic_20261214/V16_SteamFade_20261215")
PKG = '/Game/Weapons/HK416/HeavyHydraulic_20261214/VFX/NS_HH_WhiteSteam'
EMITTER = 'Muzzle_Smoke'
REMAINING = 'User.HHSteamSecondsLeft'
FLOAT = '/Script/Niagara.NiagaraFloat'
EXPR = '/Script/NiagaraEditor.NiagaraExt_StackInputData_HlslExpression'
E = u.EditorAssetLibrary

def configure(ns):
    if ns is None or ns.get_outermost().get_path_name()!=PKG:
        raise RuntimeError("Expected the HK416 white-steam instance")
    api=u.get_default_object(u.NiagaraToolset_System)
    varlist=api.call_method('GetUserVariables',(ns,)).export_text()
    if REMAINING not in varlist:
        var=u.NiagaraExt_UserVariable()
        var.import_text('(Name="'+REMAINING+'",Type=(ClassStructOrEnum="'+FLOAT+'",UnderlyingType=2))')
        api.call_method('AddUserVariables',(ns,[var]))

    def put(script,module,key,kind,value):
        if not u.RainAssetEditor.set_input(ns,EMITTER,script,module,key,kind,value):
            raise RuntimeError('Cannot write '+module+'/'+key)
    def expr(script,module,key,code):
        put(script,module,key,EXPR,'(HlslExpression="'+code+'")')

    # Birth snapshots the remaining time of THIS pulse. New shots do not refresh
    # older particles. The default covers the Niagara editor preview.
    spawn='ParticleSpawnScript'
    update='ParticleUpdateScript'
    lifetime='(User.HHSteamSecondsLeft>0.0 ? User.HHSteamSecondsLeft : 5.0)'
    for key in ('Lifetime Min','Lifetime Max'):
        expr(spawn,'InitializeParticle',key,lifetime)

    # A soft 30 ms onset, immediate thinning and a fine tail with a zero slope
    # at expiry. Only particle age drives alpha after birth.
    age='saturate(Particles.NormalizedAge)'
    # Expand smoothstep for the Niagara CPU Vector VM.
    def soft(start,end):
        t=f'saturate((Particles.NormalizedAge-{start})/{end-start:.6f})'
        return f'({t}*{t}*(3.0-2.0*{t}))'
    alpha=(soft(0.,.006)+' * (0.24 + 0.76*pow(2.0,-11.0*'+age+'))'
           ' * (1.0-0.93*'+age+') * (1.0-'+soft(.90,1.)+')')
    expr(update,'ScaleColor','Scale Alpha',alpha)

    # The original short puff used downward acceleration throughout. Let the
    # initial jet slow down and disperse instead of dropping off screen.
    source=u.load_asset('/Game/Weapons/GunplayFX/NS_FPS_MuzzleSmokeStreamV9')
    rise=E.get_metadata_tag(source,'GunplayV9.Rise')
    spread=E.get_metadata_tag(source,'GunplayV9.Spread')
    if not rise or not spread: raise RuntimeError('Missing inherited smoke module names')
    put(update,'Drag','Drag',FLOAT,'(Value=2.4)')
    put(update,rise,'Gravity','/Script/CoreUObject.Vector3f','(X=0,Y=0,Z=4.0)')
    # Keep the immediate bloom, limit the accumulated area during rapid fire.
    size=('Particles.SmokeBirthSize * (0.76+2.25*(1.0-pow(2.0,-20.0*'+age+'))+'+age+')'
          ' * lerp(1.0,clamp(User.SmokeSpreadScale,1.0,1.8),'+soft(.015,.40)+')')
    expr(update,spread,'Particles.SpriteSize',size)
    E.set_metadata_tag(ns,'Hydraulic.SteamFade','V16 / 5 seconds per trigger / normalized age alpha')
    return {'package':PKG,'lifetime':lifetime,'alpha':alpha,'size':size,'remaining':REMAINING,
            'duration_s':5.0,'burst_s':0.125,'drag':2.4,'gravity_z':4.0}

def publish():
    if Path(u.Paths.project_dir()).resolve()!=ROOT: raise RuntimeError('Unexpected project')
    editor=u.get_editor_subsystem(u.UnrealEditorSubsystem)
    if editor and editor.get_game_world(): raise RuntimeError('Preserve active PIE')
    if any(p.get_path_name()==PKG for p in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()):
        raise RuntimeError('Unsaved white-steam asset')
    ns=u.load_asset(PKG)
    receipt=configure(ns)
    if not u.RainAssetEditor.compile_rain(ns): raise RuntimeError('White steam compile failed')
    if not u.EditorLoadingAndSavingUtils.save_packages([ns.get_outermost()],False):
        raise RuntimeError('White steam save failed')
    OUT.mkdir(exist_ok=True,parents=True)
    (OUT/'steam_receipt.json').write_text(json.dumps(receipt,indent=2),encoding='utf-8')
    u.log('HH16_STEAM_SAVED '+ns.get_path_name())

if __name__=='__main__':
    try: publish()
    finally: gc.collect()
