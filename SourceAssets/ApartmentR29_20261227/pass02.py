from blocks import *
def apply(w,lookup):
    return dict(meshes=mount(lookup,'Kiosks'))
def after_load(w):
    from measure import survey
    survey(w,base/'pass02/scope.json')
    import importlib,diagnose
    importlib.reload(diagnose)
    diagnose.inspect_corner(w)
