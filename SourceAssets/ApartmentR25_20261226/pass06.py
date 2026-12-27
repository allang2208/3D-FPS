from assembly import *
def apply(w,lookup):
    refs={}
    for k,row in read(base/'Brackets/meshes.json').items():
        a=lookup['A25_'+k]
        m=import_part('Brackets',k,row,assign,True)
        replace_keep(a,m)
        materials_by_role(a,{'Surface':'Accessories'})
        refs[k]=package(m)
    return refs
def after_load(w):
    from readback import check
    check(w,base/'pass06')
