from blocks import *
def apply(w,lookup):
    row=read(base/'Crown/meshes.json')['RailYard']
    m=ingest('Crown',base/'Crown'/row['file'],row['name'],{'District':load(out+'/Materials/MI_A29_Bays')})
    swap(lookup['A29_RailYard'],m)
    return dict(far=package(m))
def after_load(w):
    from readback import verify
    verify(w,base/'pass08')
