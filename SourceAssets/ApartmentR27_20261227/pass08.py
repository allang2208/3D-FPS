from kit import *
def apply(w,lookup):
    updates={}
    for tag in read(base/'pass02/saved.json')['edit']['upholstery'].values():
        for idx,role in tag:
            if role in updates:continue
            mat=load(out+'/Materials/M_A27_Warp_'+role)
            nodes=list(L.get_material_expressions(mat))
            direct=[q for q in nodes if prop(q,'texture') and package(prop(q,'texture')).endswith('T_A27_Yarn_N')]
            old_grout=[q for q in nodes if prop(q,'texture') and package(prop(q,'texture')).endswith('T_ConcreteRough_01_N')]
            rough=next(n for n in nodes if isinstance(n,u.MaterialExpressionCustom) and 'saturate(X.r+.12*Y.x)' in prop(n,'code'))
            mat.modify()
            wire(direct[0],rough,'Y')
            for n in old_grout:L.delete_material_expression(mat,n)
            finish(mat)
            updates[role]=len(old_grout)
    return updates
def after_load(w):
    from readback import check
    check(w,base/'pass08')
