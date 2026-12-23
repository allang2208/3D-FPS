"""Bake contact samples in Jason mesh space. No JSON parsing or bone ticks on the server."""
from pathlib import Path
import argparse
import json

parser = argparse.ArgumentParser()
parser.add_argument('r9', type=Path, help='Stage4AttacksR9 production source')
source = parser.parse_args().r9 / 'Attacks'
dest = Path(__file__).resolve().parents[3] / 'Source/FPSGAME/Monsters/PriestessGuardTracks.inl'
timings = json.loads((source/'Timing.json').read_text(encoding='utf-8-sig'))
lines = ['// From Stage4AttacksR9 via Tools/PriestessGuardSet/Stage5Lord/bake.py. 60 Hz, cm, +Y forward.',
         'namespace PriestessTracks', '{',
         'struct FBlade { FVector Tip, Heel, Edge, Toe, Butt; };',
         'struct FTrack', '{',
         '    int32 End, Release, Start, Peak, Split, EndHit, Recoverable;',
         '    const FBlade* Samples;',
         '    const float* Travel;',
         '    float Distance(float Frame) const', '    {',
         '        if (!Travel) return 0.f;',
         '        const float T = FMath::Clamp(Frame, 0.f, float(End));',
         '        const int32 I = FMath::FloorToInt(T);',
         '        return FMath::Lerp(Travel[I], Travel[FMath::Min(End, I + 1)], T - I);',
         '    }', '};']

for tag in ('Thrust','Sweep','Chop','ChargeThrust','Whirlwind'):
    t = timings[tag]
    p = json.loads((source/(tag+'_path.json')).read_text(encoding='utf-8-sig'))
    m = t['markers']
    first, last = m['ContactStart'], m['ContactEnd']
    lines.append('static const FBlade '+tag+'Frames[] = {')
    for row in p['points_cm'][first:last+1]:
        coords = ['FVector('+', '.join(f'{n:.2f}' for n in row[i])+')' for i in (0,1,3,5,6)]
        lines.append('    {'+', '.join(coords)+'},')
    lines.append('};')
    travel = 'nullptr'
    if t['root_motion']:
        travel = tag+'Travel'
        values = [f'{n:.3f}f' for n in p['trajectory_y_cm']]
        lines.append('static constexpr float '+travel+'[] = {')
        for i in range(0,len(values),10):
            lines.append('    '+', '.join(values[i:i+10])+',')
        lines.append('};')
    markers = [t['frames'], m['Release'], first, m['Contact'], m.get('SecondStart',last+1), last, m['CanInterrupt']]
    lines.append('static const FTrack '+tag+' = {'+', '.join(map(str,markers))+', '+tag+'Frames, '+travel+'};')
lines.append('}')
dest.write_text('\n'.join(lines)+'\n',encoding='utf8')
