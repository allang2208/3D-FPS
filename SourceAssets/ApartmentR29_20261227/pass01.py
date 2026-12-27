from blocks import *
def apply(w,lookup):
    return dict(meshes=mount(lookup,'Arrival'),canopy=put_trees(lookup,read(base/'Arrival/plantings.json')))
def after_load(w):
    from measure import survey
    survey(w,base/'pass01/scope.json')
