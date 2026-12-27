from outside import *
from atmosphere import air
def apply(w,lookup):
    # Components with a fully modeled silhouette retain that geometry. Use a common glazing shader only on legacy bay window slots.
    gallery=load(out+'/Materials/M_A24_Gallery')
    setp(gallery,used_with_instanced_static_meshes=True)
    finish(gallery)
    for key,clr,level in [('Pewter',(.83,.935,1.),.714),('Apricot',(1.,.646,.329),.859),('Oyster',(1.,.823,.611),.775)]:
        instance(gallery,'MI_A24_'+key,{'Gain':level,'Public':.16},{'Tint':clr})
    windows=0
    for n,a in lookup.items():
        if not n.startswith('EX25_BAY_B') or not n[10:14].isdigit():continue
        num=int(n[10:14])
        if num<37 or num>71:continue
        panel=material(['Apricot','Oyster','Pewter','Oyster'][num%4])
        for c in a.get_components_by_class(u.StaticMeshComponent):
            if not c.static_mesh:continue
            for i in range(c.get_num_materials()):
                if '/MI_A23_Dock_' in (package(c.get_material(i)) or ''):
                    surface(c,i,panel);windows+=1
    rows=read(base/'Seawall/meshes.json')
    for k,row in rows.items():attach(lookup,'Harbor_'+k,import_part('Seawall',k,row),coast=True)
    reduced=[]
    for label,a in lookup.items():
        if not label.startswith('A24_Harbor_'):continue
        c=a.static_mesh_component;m=c.static_mesh
        if not package(m).startswith(out+'/'):raise ValueError(label)
        settings=S.get_lod_build_settings(m,0)
        if prop(settings,'distance_field_resolution_scale',0.)>0:
            setp(settings,distance_field_resolution_scale=0.)
            S.set_lod_build_settings(m,0,settings)
            save(m);reduced.append(label)
    mist=air(lookup,1.68,1.43,1.58)
    cube=rebake(w,lookup,'E')
    return dict(windows=windows,shore=len(rows),distancefields=reduced,sea=ocean(lookup,'E',.00161,.0131,cube,'Strait.hlsl'))
