"""Expand the live LP/PS/AP game balance into five additional fictional inventory groups."""
from pathlib import Path
import json
here = Path(__file__).resolve().parent
project = here.parents[3]
data = project/'Content/ColdSteelData'
source = Path('F:/FPSGAMEData/ArtProduction/SourceAssets/Items/AmmoCartons_20261231/TierExpansionR3')
batch = project/'Work/AmmoTierExpansion_20261231'
groups = json.loads((here/'tiers.json').read_text(encoding='utf8'))
def read(p):
    return json.loads(p.read_text(encoding='utf-8-sig'))

def plans():
    ammo = {r['id']:r for r in read(data/'ammo_types.json')['types']}
    recipes = {r['output']['item']:r for r in read(data/'ammo-crafting-recipes.json')['recipes']}
    for group in groups:
        base = group['group']
        for level,tag in enumerate([group['blue'],'AP'],1):
            uid = base+'_'+{'PS':'ps','+P':'p','AP':'ap'}[tag]
            ref = 'ammo_762_ps' if level==1 else 'ammo_762_ap'
            row = dict(ammo[ref], id=uid, group=base, group_name=ammo[base]['group_name'],
                       name=tag, order=ammo[base]['order']+level, allow_infinite_reserve=False,
                       icon='Icons/AmmoCartons_20261231/'+uid+'.png')
            recipe = dict(id='craft_'+uid, inputs=recipes[ref]['inputs'],
                          output=dict(item=uid,count=group['batch'][level-1]))
            yield row, recipe, group['caliber']+' '+tag
