from dependencies import *
def paths():
    d=json.load(open(live/'ColdSteelData/modular_outfits.json',encoding='utf-8-sig'))
    p=next(v for k,v in d['profiles'].items() if 'PistolFamily/R3/M1911/Single/' in k)
    h=next(v for k,v in d['body_variants']['kaitlin']['profiles'].items() if 'SK_PitViper2011_Manny' in k)
    return {k:v.split('.')[0][6:] for k,v in dict(Wrist=p['native_bare_skin'],Jason=p['base'],Kaitlin=h['native_bare_skin'],Glove=d['items']['ue_modern_tactical_gloves']['rig_meshes']['M1911']).items()}
if __name__=='__main__':
    p=paths();pending=[live/(k+'.uasset') for k in p.values()];known=set()
    while pending:
        f=pending.pop()
        if f in known or not f.is_file():continue
        known.add(f);mirror(f,stage/f.relative_to(live))
        for s in set(re.findall(rb'/Game/[-a-zA-Z_0-9/]+',f.read_bytes())):
            k=s.decode()[6:]
            if '/Animations/' not in k and not k.startswith('Maps/') and '/Audio/' not in k:pending.append(live/(k+'.uasset'))
    (job/'garments.json').write_text(json.dumps(p))
