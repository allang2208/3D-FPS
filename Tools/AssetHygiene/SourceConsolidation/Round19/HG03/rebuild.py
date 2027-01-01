"""Seed a new author directory once, then regenerate independently via --out."""
import argparse, hashlib,json,os,shutil,sys,subprocess
from pathlib import Path as P
a=argparse.ArgumentParser()
a.add_argument('author',type=P)
a.add_argument('--seed',type=P,help='FPSGAMEData root')
a.add_argument('--out',type=P)
args=a.parse_args()
src=args.author.resolve()
here=P(__file__).resolve().parent
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
if args.seed:
    src.mkdir(parents=True,exist_ok=False)
    w=args.seed/'ArtProduction/SourceAssets/Weapons'
    proj=here.parents[4]
    spin=w/'G18DualSpinR3_20261218'
    pair=w/'PistolPairAudit_20261218/Motion'
    g=w/'G18X13_20261218'
    donor=g/'Inputs/Work/PistolFamily_20261217/M1911'
    drum=w/'G18Drum50Upgrade_20261230/Production'
    icons=args.seed/'Content/ColdSteelData/AttachmentIcons20260913'
    pulse=w/'G18Pulse18_20261229'
    files={}
    expected={}
    def seed(p,name,digest=None):
        q=src/name
        q.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(p,q)
        h=sha(q)
        if digest and h!=digest:raise ValueError(str(p))
        files[str(name)]={'sha256':h,'from':str(p.resolve())}
    seed(g/'rig_single.npz','rig_single.npz')
    fix=w/'PistolFixes_20261225'
    seed(fix/'Masters/g18_grip_opt.npz','g18_grip_opt.npz')
    for root,sub,roles in [(g,'reference',['Single']),(w/'G18X13_Hands_R2_20261218','',['Single','Left']),(w/'G18X13_Game_R2_20261218','drum',['Single','Left'])]:
        for role in roles:
            for source in (root/role).glob('*.npz'):
                seed(source,P(sub)/role/source.name)
    expected[str(P('grip/g18_fix_report.json'))]=sha(fix/'Receipts/g18_fix_report.json')
    seed(donor/'rig.npz','donor/rig.npz')
    for row in json.loads((spin/'motion.json').read_text()):
        key=P(row['side'])/(row['key']+'.npz')
        seed(pair/key,'pair'/key,row['sha256'])
        seed(donor/key,'donor'/key,row['donor_sha256'])
        expected[str('spin'/key)]=sha(spin/'Motion'/key)
    for side in 'lr':
        for action in ('idle','idle_empty'):
            key=P(side)/(action+'.npz')
            seed(w/'G18X13_Hands_R2_20261218'/key,key)
    seed(next((drum/'IconsRaw').glob('*raw.png')),'raw.png')
    seed(icons/'FramedFirearms/reargrip_phantom_reargrip.png','bezel.png')
    name='ue_g18_magazine_g18_drum_50.png'
    expected[str(P('icons')/name)]=sha(icons/'FramedFirearms'/name)
    expected[str(P('icons')/name.replace('.png','_unframed.png'))]=sha(icons/name)
    for p in (pulse/'Game_R28/Original').glob('*/*.wav'):
        seed(p,'sfx'/p.relative_to(pulse/'Game_R28'))
    for rel in ('Game_R28/mix.py','Game_R28/sources.json','Game_R29/prepare.py'):
        seed(proj/'Tools/Weapons'/pulse.name/rel,P('Tools/Weapons')/pulse.name/rel)
    seed(proj/'Tools/AudioPipeline/master_audio.py','Tools/AudioPipeline/master_audio.py')
    for p in (pulse/'Game_R29/Masters').glob('*.wav'):
        expected[str(P('Weapons')/pulse.name/p.relative_to(pulse))]=sha(p)
    (src/'manifest.json').write_text(json.dumps(dict(inputs=files,outputs=expected),indent=2),'utf8')
if args.out:
    out=args.out.resolve()
    out.mkdir(parents=True,exist_ok=False)
    meta=json.loads((src/'manifest.json').read_text('utf8'))
    for k,v in meta['inputs'].items():
        if sha(src/k)!=v['sha256']:raise ValueError(k)
    def execute(path,*params):
        subprocess.run([sys.executable,'-B','-I',here/'restricted.py',src,out,out/(path.stem+'-reads.json'),path,*params],cwd=out,env={**os.environ,'FPS_ART_ROOT':str(out)},check=True)
    execute(here/'grip.py',src,out/'grip')
    execute(here/'spin.py',src,out/'spin')
    execute(here/'drum.py',src,out/'icons')
    pulse=P('Weapons/G18Pulse18_20261229')
    for k in meta['inputs']:
        if P(k).parts[0]=='sfx':
            q=out/pulse/'Game_R28'/P(k).relative_to('sfx')
            q.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(src/k,q)
    for rel in ('Game_R28/mix.py','Game_R29/prepare.py'):
        execute(src/'Tools'/pulse/rel)
    checks={k:dict(expected=v,actual=sha(out/k),match=sha(out/k)==v) for k,v in meta['outputs'].items()}
    (out/'evidence.json').write_text(json.dumps(checks,indent=2),'utf8')
    print('different:',[k for k,v in checks.items() if not v['match']])
    if not all(v['match'] for v in checks.values()):sys.exit(1)
