from assembly import *
def apply(w,lookup):
    import finishes
    finishes.belt(lookup)
    direct={'CoffeeService':['AP_Living_Tray'],'PlaceSettings':['KP_DiningDressing'],'Planter':['AP_Planter'+str(i) for i in range(6)]}
    installed={}
    for key,row in read(base/'Tailored/meshes.json').items():
        label={'Parasols':'A25_Umbrellas','HallTable':'A24_EntryTray'}[key]
        m=import_part('Tailored',key,row,assign,True)
        replace_keep(lookup[label],m)
        installed[label]=package(m)
    for key,row in read(base/'Decor/meshes.json').items():
        m=import_part('Decor',key,row,assign,True)
        for label in direct.get(key,['A24_'+key]):
            a=lookup[label]
            replace_keep(a,m)
            installed[label]=package(m)
    return dict(objects=installed)
def after_load(w):
    from readback import check
    check(w,base/'pass04')
