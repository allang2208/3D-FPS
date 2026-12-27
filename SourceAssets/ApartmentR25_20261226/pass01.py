from kit import *
def apply(w,lookup):
    c=lookup['BAY_Water'].static_mesh_component
    before=package(c.get_material(0))
    if before!='/Game/Props/ApartmentR24/Materials/MI_A24_Sea_G':raise RuntimeError(before)
    original=load('/Game/Props/ApartmentR23/Materials/MI_A23_Sea_F')
    surface(c,0,original)
    return dict(previous=before,restored=package(original),cube=package(L.get_material_instance_texture_parameter_value(original,'BayReflection')))
def after_load(w):
    c=next(a for a in actors(w) if a.get_actor_label()=='BAY_Water').static_mesh_component
    assert package(c.get_material(0)).endswith('/MI_A23_Sea_F')
