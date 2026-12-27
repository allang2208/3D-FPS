from surface2 import *
def equipment(lookup):
    # Preserve the live running belt scroll, original screen/display and atmospheric inputs.
    original=lookup['AP7_TrainingBelt'].static_mesh_component.get_material(0)
    running=cast('Belt','Speed')
    slab=L.get_material_property_input_node(running,u.MaterialProperty.MP_FRONT_MATERIAL)
    v=node(running,'TextureCoordinate')
    uv=custom(running,'return float2(U.x*2.93,U.y*7.6+P*.5);',{'U':v,'P':param(running,'DevicePhase',0.)},2)
    wear=node(running,'TextureSample',texture=load(out+'/Textures/T_A26_Contact'),sampler_type=u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    wire(uv,wear,'UVs')
    for pin,key,code in [('BaseColor','BASE_COLOR','return B*(1.+contact*(.19+.18*W.g-.37*W.b))+.031*W.r*contact;'),('Roughness','ROUGHNESS','return clamp(B-.172*contact*(.58+W.g)+.055*W.r,.34,.92);')]:
        propkey=getattr(u.MaterialProperty,'MP_'+key)
        source=L.get_material_property_input_node(running,propkey)
        expr=custom(running,'float d=abs(U.x-.5);float contact=exp(-80.*(d-.17)*(d-.17));'+code,{'U':v,'W':wear,'B':source},3 if pin=='BaseColor' else 1)
        wire(expr,slab,pin);L.connect_material_property(expr,'',propkey)
    finish(running)
    belt=instance(running,'MI_A26_Speed',{'Ordinal':40.,'Gain':.64})
    assert {'DevicePhase','DeviceActive'}.issubset({str(k)for k in L.get_scalar_parameter_names(belt)})
    surface(lookup['AP7_TrainingBelt'].static_mesh_component,0,belt)
    # Machine bodies keep the previous parameter table. Non-metal control/readout surfaces are untouched.
    master=cast('Legacy','Lacquer')
    prev=L.get_material_property_input_node(master,u.MaterialProperty.MP_FRONT_MATERIAL)
    uv=node(master,'TextureCoordinate')
    pattern=node(master,'TextureSample',texture=load(out+'/Textures/T_A26_Contact'),sampler_type=u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    wire(custom(master,'return U*3.61;',{'U':uv},2),pattern,'UVs')
    for pin,key,q in [('BaseColor','BASE_COLOR','return saturate(B*(.96+.129*W.b)+.064*W.r*t);'),('Roughness','ROUGHNESS','return clamp(B+.109*(W.g-.5)+.097*W.r-.102*t,.13,.98);')]:
        pk=getattr(u.MaterialProperty,'MP_'+key)
        prevpin=L.get_material_property_input_node(master,pk)
        shader=custom(master,'float t=saturate(W.g*1.36-.22)*Touch;'+q,{'W':pattern,'Touch':param(master,'Touch',.55),'B':prevpin},3 if key=='BASE_COLOR' else 1)
        wire(shader,prev,pin);L.connect_material_property(shader,'',pk)
    finish(master)
    cache={};count=0
    for name,a in lookup.items():
        if not name.startswith(('AP_Gym_','AP7_WeightMarks','AC_Hardware_Gym','AP_Container_Gym_','AP_Container_Entry_Storage_')):continue
        for c in a.get_components_by_class(u.StaticMeshComponent):
            if not c.static_mesh:continue
            for j in range(c.get_num_materials()):
                mat=c.get_material(j);path=package(mat) or ''
                if '/MI_A25_Wrap_' not in path:continue
                role=path.split('Wrap_')[-1]
                if role not in cache:
                    nm='MI_A26_Handled_'+role
                    m=load(out+'/Materials/'+nm) if E.does_asset_exist(out+'/Materials/'+nm) else A.duplicate_asset(nm,out+'/Materials',mat)
                    L.set_material_instance_parent(m,master)
                    L.set_material_instance_scalar_parameter_value(m,'Touch',.94 if role in ('Nickel','Steel','GraphiteGrip','Chrome','Titanium') else .38)
                    L.update_material_instance(m);save(m);cache[role]=m
                surface(c,j,cache[role]);count+=1
    return count
