"""Create local copies of the two foreground shaders. Keep the distant, cheaper version from R28."""
from kit import *
def copy(source,name):
    key=out+'/Materials/'+name
    return load(key) if E.does_asset_exist(key) else A.duplicate_asset(name,out+'/Materials',source)
def foreground():
    model=copy(load('/Game/Props/ApartmentR28/Materials/M_A28_District'),'M_A29_Frontage')
    changes=[]
    for n in L.get_material_expressions(model):
        if not isinstance(n,u.MaterialExpressionCustom):continue
        code=prop(n,'code')
        if 'float family=' in code:
            setp(n,code=(r/'rooms.hlsl').read_text('utf8'))
            changes.append('interior')
        elif 'f==7.||f==8.'in code and 'float3(.047,.128,.184)' in code:
            setp(n,code="""float f=floor(abs(H.y-.5)+.5);
                float3 sheet=float3(.033,.086,.118)+float3(.014,.038,.046)*V.a;
                return f==9.?C+float3(.394,.372,.342)*V.a:f==11.?C*(1.-.76*V.a):f==7.||f==8.?lerp(C,sheet,saturate(.973*V.a)):C;""")
            changes.append('tint')
        elif 'return E+V.rgb*' in code:
            setp(n,code=code.replace('return E+V.rgb*','return E*.776+V.rgb*'))
            changes.append('fixture')
    if 'interior' not in changes:raise RuntimeError('No architectural surface')
    finish(model)
    return instance(model,'MI_A29_Bays',{'Glow':1.18,'WindowGain':.437})
def apply_glass(lookup):
    mat=foreground()
    selected=['A28_'+n for n in ('ArcadeWest','ArcadeEast','WestBlocks','EastBlocks','LanewaysWest','LanewaysEast')]
    for key in selected:surface(lookup[key].static_mesh_component,0,mat)
    return selected
def promenade(lookup):
    model=copy(load('/Game/Props/ApartmentR28/Materials/M_A28_Street'),'M_A29_Walk')
    # Use existing texel footprint to break up painted decking; the narrow carriers have a separate sheen.
    changed=0
    for n in L.get_material_expressions(model):
        if not isinstance(n,u.MaterialExpressionCustom):continue
        code=prop(n,'code')
        if 'float timber=' in code:
            setp(n,code="""float k=floor(abs(H.y-.5)+.5);
            float3 tint=T*T;
            float id=floor(H.x);
            float lum=dot(D,float3(.21,.715,.075));
            float2 grid=U*float2(6.0,8.);
            float2 fw=max(fwidth(grid),.002);
            float2 seam=1.-smoothstep(.023,.068+fw*.33,abs(frac(grid)-.5));
            float2 resolved=1.-smoothstep(.175,.88,fw);
            float timber=.91+.115*sin(U.x*3.51+U.y*171.)-.37*seam.y*resolved.y;
            float v=k==0.?.71+lum*1.16:k==2.?timber:k==5.?.69+1.43*lum:.911+.33*lum;
            float3 panel=tint*(.714+.192*frac(floor(grid.x)*.618)+.184*lum)+float3(.055,.082,.093)*max(seam.x*resolved.x,seam.y*resolved.y);
            float3 finish=lerp(tint*v,panel,id==14.?1.:0.);
            if(id==16.||id==17.)finish*=.781+.681*lum;
            return saturate(finish*lerp(1.,.839,Wet));""")
            changed+=1
    if not changed:raise RuntimeError('Surface tint missing')
    finish(model)
    mat=instance(model,'MI_A29_Walk',{'Glow':1.45})
    names=['A28_'+n for n in ('WestPier','EastPier','Market','Transit','Steps','Landing')]
    for key in names:surface(lookup[key].static_mesh_component,0,mat)
    return names
