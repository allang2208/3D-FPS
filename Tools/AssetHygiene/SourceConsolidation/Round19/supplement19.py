"""Archive the final scoped dependencies before any source is changed."""
from bindings19 import *
from more19 import extra,tactics
MAGTOOLS=U/'M1911MagAndWindow_20261227'
MAG=W/MAGTOOLS.name
SPLIT=U/'M1911SplitBolt_20261227'
SPLITART=W/SPLIT.name
STEP1=MAGTOOLS/'step1_build_m1911_mags_cad_and_pbr.py'
STEP2=MAGTOOLS/'step2_upgrade_splitbolt_and_deadeye_rigs_blender.py'
STEP3=MAGTOOLS/'step3_import_m1911_mags_and_rigs_ue5.py'
STEP3C=MAGTOOLS/'step3c_reimport_splitbolt_6rigs_ue5.py'
STEP10=SPLIT/'step10b_export_splitbolt_retopo_6rigs_blender.py'
PULSE=U/'G18Pulse18_20261229/mw19.py'
DE=TOOLS/'DE50Tactical_20261228/motion.py'
G18DONOR=W/'G18X13_20261218/Inputs/Work/PistolFamily_20261217/M1911'
PITDONOR=W/'GunplayCalibration_20261218/Inputs/Work/PistolFamily_20261217/PitViper2011/rig.npz'
DWTOOL=TOOLS/'DW715_Basilisk_20261219'
DWBASE=W/DWTOOL.name
RTOOL=TOOLS/'RSH12ForegripDraw_20261222'
R2S={RTOOL/'author_reverse_holster_r2.py', RTOOL/'export_and_audit_r2.py'}
def targets(g):
    return {'HG01':{STEP1,STEP2,STEP3,STEP10},'HG03':{PULSE},'HG04':{DE},'HG05':{DWTOOL/'build.ps1'},'HG06':R2S}.get(g,set())
def rig_origins(g):
    if g=='HG03':
        return {'G18Bases/'+n.replace('\\','/'):Path(v['from']) for n,v in load(WORK/g/'current/manifest.json')['inputs'].items()if Path(v['from']).is_relative_to(G18DONOR)}|{'G18Bases/donor/Mesh.npz':G18DONOR/'Mesh.npz'}
    if g=='HG04':return {'ContactBasis/PitViper/rig.npz':PITDONOR}
    return {}
def supplemental(g):
    original=receipt(g)
    inc,skips=expand(g);z,needed=bindings(g)
    inc.update(needed);inc.update(targets(g));inc.update(files(HAND))
    inc.update(OW/(n+'.uasset')for n in extra(g,OW)+tactics(g,OW))
    for p in ('PistolFamily_20261217/Game_R3','DualAkimboMW19_20261220')if g<'HG05'else ('DualRevolversMW19_20261220',):
        q=W/p
        if q.is_dir():inc.update(walk(q,skips))
    for q in [TOOLS/('DualAkimboMW19_20261220'if g<'HG05'else 'DualRevolversMW19_20261220'),U/'G18Pulse18_20261229']:
        if q.is_dir()and q.name!='G18Pulse18_20261229':inc.update(walk(q,skips))
    if g=='HG01':
        inc.update(Path(n)for n in load(WORK/g/'shared-supplement.json'))
        inc.add(STEP3C)
        inc.update(Path(v[k0])for v in load(WORK/g/'superseded.json')for k0 in ('new','old','package'))
    if g=='HG02':inc.update(Path(v['live'])for v in load(WORK/g/'release-candidates.json'))
    if g=='HG03':
        for v in load(WORK/g/'current/manifest.json')['inputs'].values():
            p=Path(v['from']);require(sha(p)==v['sha256'],p);inc.add(p)
        inc.update(files(G18DONOR))
    if g=='HG04':
        inc.add(PITDONOR)
        for q in (W/'DesertEagleFerro_20261227/Model_R5/Work/Final',W/'DesertEagleFerro_20261227/Model_R6/Work/Final'):
            if q.is_dir():inc.update(files(q))
    if g in ('HG05','HG06'):
        inc.update(files(OW/REVOLVERS));inc.update(files(OW/'DualRevolverReload20261022'))
    inc.update([HERE/'more19.py',HERE/'read_parts.py',HERE/'bindings19.py'])
    inc.update(walk(HERE/g,skips))
    for p in inc:
        immutable_origin=p.is_relative_to(G18DONOR)or p==PITDONOR or (p.is_relative_to(W/'DesertEagleFerro_20261227')and 'Final'in p.parts)
        require((allowed(p)or immutable_origin)and plain(p)and p.is_file(),p)
    more={rel(p):p for p in inc if rel(p)not in original}
    more['Evidence/ledger-at-entry.xlsx']=LEDGER
    print(g,'additions',len(more),sum(q.stat().st_size for q in more.values())//1048576,flush=True)
    if 'backup'in sys.argv:archive(g,'Inputs',more)
if __name__=='__main__':
    for g in sys.argv[1:]:
        if g in GUN:supplemental(g)
