from pathlib import Path
import json
T=Path(__file__).resolve().parent;P=T.parents[1];W=P/'Work'/T.name
rows=json.loads((W/'pieces.json').read_text('utf8'))
def material(g,n,b,slot):
    if g=='drum':return 'Poly' if 'Polymer' in slot else 'Metal' if 'Steel' in slot else 'Glass'
    if 'M16Dawn' in slot or 'M16Astral' in slot:
        for part in ['Body','Handguard','Barrel','Chassis']:
            if slot.endswith('_'+part):return part
        if 'Crystal' in slot:return 'Jewel'
        if 'Emissive' in slot:return 'Gold'
        if 'StarCore' in slot:return 'Core'
        return 'Azure'
    if g in ('OT','DV','AO','ext'):return 'Factory'
    return 'Steel' if 'Metal' in slot or 'Saddle' in slot else 'Dark'
def iterparts(v=None,f=None):
    for i,(g,n,b,slot) in enumerate(rows):
        if g.startswith('R') and v and v!='AO':continue
        if g in ('OT','DV','AO') and v and g!=v:continue
        coat=material(g,n,b,slot)
        grip=g if g in ('vertical','angled','tactical_vertical','prism','canted') else None
        if grip and f and f!=grip:continue
        if b=='WPN_SOCKET_Magazine' or g in ('drum','ext'):
            for bone in (5,6):yield i,coat,bone,('std' if b=='WPN_SOCKET_Magazine' else g),grip
        else:
            bone={'WPN_bolt':1,'WPN_ChargingHandle':2,'WPN_ChargingHandleLatch':2,'WPN_BoltCatch':3,'WPN_Trigger':4}.get(b,0)
            if g.startswith('R'):bone=7+int(g[1:])
            yield i,coat,bone,None,grip
emission={'Gold':(1.8,.52,.06),'Jewel':(1.1,.4,.025),'Core':(.1,.65,2.8),'Azure':(.06,.32,1.4)}
