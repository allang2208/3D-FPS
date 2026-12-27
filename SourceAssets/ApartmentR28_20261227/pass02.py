import tide,importlib
importlib.reload(tide)
from measure import *
def apply(w,lookup):
    return {folder:tide.install(folder,lookup,1.)for folder in ('Quay','Precinct','Life','Porch','Skyline')}
def after_load(w):
    survey(w,base/'pass02/scope.json')
