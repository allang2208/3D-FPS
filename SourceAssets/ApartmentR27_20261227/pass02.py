import importlib,cloth,raking
importlib.reload(cloth);importlib.reload(raking)
from kit import *
def apply(w,lookup):
    return dict(lights=raking.reflect(lookup,1.),upholstery=cloth.lounge(lookup))
