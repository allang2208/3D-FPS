"""A proposed mix for listening only. Every cue stays traceable to a single candidate."""
from compose_guard import *
def main(base):
    folder=base/'ArtProduction/SourceAssets/Characters/PriestessGuardSet20261222/Audio'/BATCH
    review=base/'ArtReviews/PriestessGuardSet20261222/Audio'/BATCH
    p={role:'A' for role in LABELS}
    for g,keys in [('B','Thrust Sweep Whirlwind Pierce Cut'),
                   ('C','Idle StunIn Stun StunOut HitToStun StunToDown'),
                   ('D','Chop ChargeThrust Cleave Knockdown Death DeathDown')]:
        p.update({k:g for k in keys.split()})
    a={k:sf.read(folder/'Candidates'/v/(v+'_'+k+'.wav'))[0] for k,v in p.items()}
    x,dry,_=reel(a,json.loads((folder/'motion.json').read_bytes()))
    for nm,x0 in [('MIX',x),('MIX_Air',dry)]:
        write(review/(nm+'.wav'),x0)
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),'-loglevel','error','-n','-i',str(review/'MIX.wav'),
                    '-codec:a','libmp3lame','-q:a','2',str(review/'MIX.mp3')],check=True)
    save(folder/'mix.json',dict(picks=p,details=f.METRICS,source=sha(folder/'provenance.json'),recipe=sha(Path(__file__))))
    print(f.METRICS[0])
if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--data-root',required=True,type=Path)
    main(cli.parse_args().data_root.resolve())
