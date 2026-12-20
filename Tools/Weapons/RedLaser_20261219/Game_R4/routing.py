"""Produce a compact routing table based on the receiver package captured in each assembly."""
from geometry import *
def issue(outputs):
    lines=[]
    for job,entry in jobs.items():
        if job+'_1' not in outputs:continue
        name=entry['definition'];body=entry['body']
        skel=(rails/(job+'_1')/'sources.txt').read_text(encoding='utf8').splitlines()[0]
        part=outputs[job+'_1'];second=outputs.get(job+'_2','')
        lines.append('    {'+', '.join('TEXT("'+x+'")' for x in (name,body,skel,part,second))+'},')
    (batch/'routes.inl').write_text('// Generated from the R4 posed assemblies by Tools/Weapons/RedLaser_20261219/Game_R4/routing.py\n'+'\n'.join(lines)+'\n')
