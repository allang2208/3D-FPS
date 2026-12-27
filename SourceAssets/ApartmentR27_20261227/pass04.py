from weaving import *
def refine(tag):
    key='M_A27_Patina_'+tag
    mat=duplicate(load(out+'/Materials/M_A27_Spun_'+tag),key)
    changes=[]
    for n in L.get_material_expressions(mat):
        if not isinstance(n,u.MaterialExpressionCustom):continue
        code=prop(n,'code')
        if 'float patina=' in code:
            setp(n,code="""float buff=.059*(W.b-.5)+.06*(F.x-.21)+.048*(.62-F.y);
                float m=clamp(M*.45+LEVEL+buff,.41,.81);
                return lerp(M,m,G.z);""".replace('LEVEL','.224' if tag=='NickelSilver' else '.289'))
            changes.append('metal')
        if 'float brushed=' in code:
            setp(n,code=code.split('float brushed=')[0]+"""
                float polished=saturate(.57*W.b+.19*F.x+.24*touch);
                float brush=.463+.062*q*D+.085*(.68-polished)+.09*(R-.39);
                return lerp(clamp(a,.2,.952),clamp(brush,.412,.576),w);""")
            changes.append('rough')
        if 'float plated=' in code:
            setp(n,code=code.split('float3 tint=')[0]+"""
                float3 tint=plated*float3(.391,.429,.473)+bronze*float3(.504,.262,.067);
                float oxide=clamp(.682+.216*W.b+.112*edge+.114*t+.08*W.g,.58,1.12);
                float neutral=(id==6.||id==10.)?.57:1.;
                float3 under=lerp(base,tint*oxide*neutral,(plated+bronze)*BLEND);
                return saturate(under+float3(.86,.92,.96)*scuff*(.59+.85*edge));""".replace('BLEND','.526' if tag=='NickelSilver' else '.294'))
            changes.append('albedo')
        if 'float intensity=' in code:
            setp(n,code=code.replace('fabric*.77','fabric*.98').replace('w*.57','w*.39').replace('.31+.97*W.b','.24+.79*W.b'))
    if not {'albedo','metal','rough'}.issubset(changes):raise RuntimeError(changes)
    finish(mat)
    donor=load(out+'/Materials/MI_A27_Spun_'+tag)
    mi=duplicate(donor,'MI_A27_Patina_'+tag)
    L.set_material_instance_parent(mi,mat);L.set_material_instance_scalar_parameter_value(mi,'Fibre',.87 if tag=='NickelSilver' else 1.06)
    L.update_material_instance(mi);save(mi)
    return mi
def apply(w,lookup):
    changes={}
    for tag in ['NickelSilver','Burnished']:
        inst=refine(tag)
        for label,parts in read(base/'pass01/saved.json')['edit'].items():
            for idx,old_tag in parts:
                if old_tag!=tag:continue
                surface(lookup[label].static_mesh_component,idx,inst)
                changes[label]=tag
    post=load(out+'/Materials/MI_A27_QuietInterior')
    L.set_material_instance_scalar_parameter_value(post,'Amount',.673)
    L.update_material_instance(post);save(post)
    return changes
