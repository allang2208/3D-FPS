"""Replace only the left support chain in an RSh-12 inspection source profile."""
import json,os
from pathlib import Path
root=Path(__file__).resolve().parent
production=Path(os.environ.get('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))
artifact=production/'SourceAssets/Weapons'/root.name
def apply(profile):
    fam=profile['family']
    change=json.loads((artifact/'Tracks'/(fam+'.json')).read_text(encoding='utf8'))
    entry=next(c for c in profile['clips'] if c['base']==change['base'])
    if abs(entry['duration']-change['duration'])>.0001:raise ValueError('Different inspect take')
    replacements={t['bone']:t for t in change['tracks']}
    entry['tracks']=[replacements.pop(t['bone'],t) for t in entry['tracks']]+list(replacements.values())
    return profile
