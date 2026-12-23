"""UE DBuffer material with a chipped groove, pale broken lips, and very short residual heat."""
def author(u,create,save):
    mel=u.MaterialEditingLibrary
    m=create('M_LBD_Score',u.Material,u.MaterialFactoryNew())
    mel.delete_all_material_expressions(m)
    m.set_editor_property('blend_mode',u.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property('material_domain',u.MaterialDomain.MD_DEFERRED_DECAL)
    def node(cls,**args):
        n=mel.create_material_expression(m,cls)
        for k,v in args.items():n.set_editor_property(k,v)
        return n
    def wire(x,y,pin):
        if isinstance(pin,int):pin=str(mel.get_material_expression_input_names(y)[pin])
        if not mel.connect_material_expressions(x,'',y,pin):raise RuntimeError(pin)
    def custom(code,ports,dim=1):
        n=node(u.MaterialExpressionCustom,code=code,output_type=getattr(u.CustomMaterialOutputType,'CMOT_FLOAT'+str(dim)))
        pins=[]
        for slot in ports:
            p=u.CustomInput()
            p.set_editor_property('input_name',slot)
            pins.append(p)
        n.set_editor_property('inputs',pins)
        for k,v in ports.items():wire(v,n,k)
        return n
    def out(n,prop):
        if not mel.connect_material_property(n,'',getattr(u.MaterialProperty,'MP_'+prop)):raise RuntimeError(prop)
    uv=node(u.MaterialExpressionTextureCoordinate)
    color=node(u.MaterialExpressionDecalColor)
    seed=node(u.MaterialExpressionComponentMask,r=True,g=False,b=False,a=False)
    born=node(u.MaterialExpressionComponentMask,r=False,g=True,b=False,a=False)
    wire(color,seed,0);wire(color,born,0)
    age=custom('return max(0.0,Clock-Birth);',dict(Clock=node(u.MaterialExpressionTime),Birth=born))
    # Decal's local Z is the long axis. Preserve coverage at segment joins.
    shape=custom("""
float x=Tc.x;
float w=sin(3.14159265*x);
float rough=sin(x*14.2+Seed*59.)+.44*sin(35.1*x+Seed*7.);
float y=(Tc.y-.5)*2.+.048*rough*w;
float a=abs(y);
float d=a/(.19+.032*w*rough);
float chip=frac(sin(dot(floor(float2(x*31.,y*18.)),float2(12.15,43.8))+Seed)*15236.42);
float inner=1.-smoothstep(.50,1.25,d);
float rim=(1.-smoothstep(.03,.58,abs(d-1.13)))*(.51+.49*chip);
float scratch=(1.-smoothstep(.017,.063,abs(y-.46)))*smoothstep(.12,.44,chip);
float dust=(1.-smoothstep(.2,.91,a))*smoothstep(.72,.97,chip);
return float3(inner,max(rim,scratch*.76),dust);
""",dict(Tc=uv,Seed=seed),3)
    inputs=dict(Bands=shape,AgeSeconds=age)
    out(custom('return saturate(Bands.x*.94+Bands.y*.76+Bands.z*.35)*(1.-smoothstep(2.35,4.05,AgeSeconds));',inputs),'OPACITY')
    out(custom('return lerp(float3(.015,.009,.006),float3(.47,.33,.19),saturate(Bands.y+.55*Bands.z));',dict(Bands=shape),3),'BASE_COLOR')
    out(custom('return float3(1.9,.27,.024)*Bands.x*exp2(-8.0*AgeSeconds);',inputs,3),'EMISSIVE_COLOR')
    out(node(u.MaterialExpressionConstant,r=.89),'ROUGHNESS')
    errors=mel.recompile_material(m)
    if errors: raise RuntimeError(str(errors))
    save(m)
    return m
