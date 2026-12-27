"""Keep the upholstery dye colours, replace the generic relief detail in the original chair and bedding masters."""
from weaving import *
MATS={'Heather':(43,5.24),'Sateen':(45,5.79),'Canvas':(22,4.41),'Tweed':(43,4.76),'Ivory':(45,6.14),'Rope':(44,3.55),'Seam':(22,5.1)}
def cover(label,path):
    key='M_A27_Warp_'+label
    source_mat=load(path)
    mat=duplicate(prop(source_mat,'parent'),key)
    slab,old=ports(mat)
    originals=[v for v in L.get_material_expressions(mat)if isinstance(v,u.MaterialExpressionCustom)]
    ordinal,rep=MATS[label]
    uv=custom(mat,'return U*D;',{'U':node(mat,'TextureCoordinate'),'D':param(mat,'WeaveScale',rep)},2)
    selector=custom(mat,'return float2(X,0.);',{'X':scalar(mat,float(ordinal))},2)
    normal,tile,_,fade=sheet(mat,uv,selector)
    linked=0
    for n in originals:
        names={str(z)for z in L.get_material_expression_input_names(n)}
        if 'D' not in names:continue
        if any((package(prop(x,'texture'))or '').endswith('/T_ConcreteRough_01_N')for x in L.get_inputs_for_material_expression(mat,n)if x and prop(x,'texture')):
            wire(normal,n,'D');linked+=1
        code=prop(n,'code')
        if 'float nap=frac' in code:setp(n,code=code.replace('(.83+.3*nap)','(.942+.108*nap)').replace('thread*.28','thread*.124'))
    if not linked:raise RuntimeError('Missing relief detail '+label)
    fres=node(mat,'Fresnel',exponent=3.44,base_reflect_fraction=0.)
    c=custom(mat,'return C*(1.+.645*(T.r-.5)*D)+sqrt(max(.004,C))*.193*V*(.36+.92*T.b);',{'C':old['BASE_COLOR'],'T':tile,'V':fres,'D':fade})
    rough=custom(mat,'return clamp(R+(T.g-.48)*.188*D,.51,.93);',{'R':old['ROUGHNESS'],'T':tile,'D':fade},1)
    nt=custom(mat,'return normalize(float3(N.xy*.72+A.xy*D*.53,max(.43,N.z)));',{'N':old['NORMAL'],'A':normal,'D':fade})
    attach(mat,slab,[(c,'BaseColor','BASE_COLOR'),(rough,'Roughness','ROUGHNESS'),(nt,'Normal','NORMAL')])
    finish(mat)
    mi=duplicate(source_mat,'MI_A27_Warp_'+label)
    L.set_material_instance_parent(mi,mat);L.update_material_instance(mi);save(mi)
    return mi
def lounge(lookup):
    applied={};cache={}
    ref=read(base.parent/old.name/'pass09/r26_audit.json')['components']
    for key,info in ref.items():
        label=info['label']
        if not label.startswith(('AP_Living_Sofa','AP_Bed','AP_Dining_Chair','AP_Office_Chair','AP_LivingRug','BP_Headwall','BP_BedRug','BP_WindowBench','A23_WindowClub','A23_Bed3Textile')):continue
        c=next(x for x in lookup[label].get_components_by_class(u.StaticMeshComponent) if compid(lookup[label],x)==key)
        for idx,p in enumerate(info['materials']):
            tag=p.split('/')[-1].removeprefix('MI_A23_')
            if tag not in MATS:continue
            if tag not in cache:cache[tag]=cover(tag,p)
            surface(c,idx,cache[tag])
            applied.setdefault(label,[]).append([idx,tag])
    return applied
