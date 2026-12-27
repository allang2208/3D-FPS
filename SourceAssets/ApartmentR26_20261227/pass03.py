from surface2 import *
def apply(w,lookup):
    m=master('Brushed')
    surface(lookup['A25_Umbrellas'].static_mesh_component,0,m)
    return dict(material=package(m))
