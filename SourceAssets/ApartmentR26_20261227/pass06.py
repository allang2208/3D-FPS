from assembly import exchange
from kit import *
def surface_detail():
    src=load(out+'/Materials/M_A26_Brushed')
    key='M_A26_Service'
    m=load(out+'/Materials/'+key) if E.does_asset_exist(out+'/Materials/'+key) else A.duplicate_asset(key,out+'/Materials',src)
    changed=0
    for node0 in L.get_material_expressions(m):
        if not isinstance(node0,u.MaterialExpressionCustom):continue
        code=prop(node0,'code')
        if 'float coat=' in code:
            setp(node0,code="""float id=floor(K.x);float edge=saturate(F.x);float t=saturate(1.-F.y);
            float metal=(id<11.||id==56.)?1.:0.;
            float bare=metal*edge*smoothstep(.56,.91,W.b);
            float cut=metal*(.31+.86*edge)*W.r;
            float softness=(id==16.||id==17.||id==18.)?1.:0.;
            float3 base=C*(.996+.19*(W.b-.5)+.15*edge+.15*metal*W.g*t-.083*t-.166*softness*t*W.g);
            float scuff=bare*.058+cut*.223;
            return saturate(base+float3(.86,.93,1.)*scuff);""")
            changed+=1
        if 'return clamp(R+.116*' in code:
            setp(node0,code='return clamp(R+.159*(W.b-.5)+.138*W.r-.221*W.g*saturate(1.-F.y),.145,.937);')
    if not changed:raise RuntimeError('Missing physical material input')
    finish(m)
    return instance(m,'MI_A26_Service',{'Gain':1.035,'Micro':1.065})
def apply(w,lookup):
    details=surface_detail()
    ids={'BenchWorks':'A25_BenchWorks','Selector':'A25_Selector','Exercise':'A24_Exercise','Weights':'AP_Gym_Weights','Flywheel':'A25_Flywheel','Stride':'A25_Stride'}
    parts=exchange(lookup,'Revised',ids,lambda name:details if name=='Surface' else material(name))
    parts.update(exchange(lookup,'Soft',{'WinterLinen':'BP_FootThrow','SummerLinen':'AP_Bed3_FootThrow','Throw':'A23_Throw'},lambda name:material('Brushed')if name=='Surface' else material(name)))
    return dict(objects=parts)
def after_load(w):
    from readback import check
    check(w,base/'pass06')
