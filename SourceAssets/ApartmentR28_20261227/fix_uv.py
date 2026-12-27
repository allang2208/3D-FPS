from kit import *
def correct():
    result={}
    for role in ['Street','Walk','District']:
        m=load(out+'/Materials/M_A28_'+role)
        changes=0
        for n in list(L.get_material_expressions(m)):
            if not isinstance(n,u.MaterialExpressionCustom):continue
            raw=prop(n,'code')
            text=raw.replace('floor(H.y)','floor(abs(H.y-.5)+.5)')
            if 'float family=' in raw:text=text.replace('float x=U.x;float lane=abs(U.y-32.4);','float x=U.x;float lane=abs((1.-U.y)-32.4);').replace('abs(U.y-26.)','abs((1.-U.y)-26.)').replace('abs(U.y-38.8)','abs((1.-U.y)-38.8)')
            if 'float2 dir = V.xy' in text:
                text=text.replace('float2 dir = V.xy','float2 dir = float2(V.x,1.-V.y)').replace('floor(K.y)','floor(1.-K.y)').replace('frac(K.y)','frac(1.-K.y)')
            if 'Night*Gain*clamp(Inv' in text:
                text=text.replace('Night*Gain*clamp(Inv,.004,.14)','(1.-smoothstep(.52,2.4,Inv))*Gain*clamp(Inv,.004,.14)')
            if 'E+V.rgb*Night*Mix*pow' in text:
                text=text.replace('E+V.rgb*Night*Mix*pow','E+V.rgb*(1.-smoothstep(.52,2.4,Inv))*Mix*pow')
            if text!=raw:
                n.modify();setp(n,code=text);changes+=1
        if changes:finish(m)
        result[role]=changes
    return result
