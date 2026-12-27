from blocks import *
import importlib,glazing
importlib.reload(glazing)
def apply(w,lookup):
    models=mount(lookup,'Terraces')
    models.update(mount(lookup,'Entrance'))
    trees=put_trees(lookup,read(base/'Entrance/pocket.json'))
    return dict(meshes=models,plants=trees,front=glazing.apply_glass(lookup),street=glazing.promenade(lookup))
def after_load(w):
    from measure import survey
    survey(w,base/'pass03/scope.json')
