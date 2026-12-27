from assembly import exchange
from surface2 import master
from imprint import printstock
from kit import *
def apply(w,lookup):
    printstock()
    if not E.does_asset_exist(out+'/Materials/MI_A26_Folia'):master('Folia','Petals',.97)
    def select(k):
        return material({'Surface':'Brushed','Petals':'Folia'}.get(k,k))
    rows=read(base/'Daily/meshes.json')
    target={k:'A24_'+k for k in rows}
    target.update({'HallTable':'A24_EntryTray','Season':'A24_Fruit','VanityInsert':'A25_VanityInsert','CoffeeService':'AP_Living_Tray','PlaceSettings':'KP_DiningDressing','Planter':['AP_Planter'+str(j) for j in range(6)]})
    mapped=exchange(lookup,'Daily',target,select)
    mapped.update(exchange(lookup,'Press',{'CaneFinal':'A25_Umbrellas'},select))
    return dict(objects=mapped)
