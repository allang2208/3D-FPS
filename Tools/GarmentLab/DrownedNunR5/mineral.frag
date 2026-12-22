#version 330 core
// Material bake in R5's bind space, metres. Four dry/soaked, base/weathered corners.
// All pigment operations are linear. Values in packed scalar channels stay linear.
uniform sampler2D posField, dryTex, oldTex, dryRM, ormTex, normalTex, fiberTex, cavityTex;
uniform float water, age;
uniform bool skin;
in vec2 uv;
layout(location=0) out vec4 bc;
layout(location=1) out vec4 orm;
layout(location=2) out vec4 normalGL;
layout(location=3) out vec4 deposit;
layout(location=4) out vec4 fabric;
layout(location=5) out vec4 f0;
float sat(float a){return clamp(a,0.,1.);}
float hash(vec3 v){
    v=fract(v*vec3(.1031,.11369,.13787));v+=dot(v,v.yzx+19.19);
    return fract((v.x+v.y)*v.z);
}
float noise(vec3 v){
    vec3 i=floor(v),f=fract(v); f=f*f*(3.-2.*f);
    return mix(mix(mix(hash(i),hash(i+vec3(1,0,0)),f.x),
           mix(hash(i+vec3(0,1,0)),hash(i+vec3(1,1,0)),f.x),f.y),
           mix(mix(hash(i+vec3(0,0,1)),hash(i+vec3(1,0,1)),f.x),
           mix(hash(i+vec3(0,1,1)),hash(i+vec3(1,1,1)),f.x),f.y),f.z);
}
float fb(vec3 x){return .58*noise(x)+.28*noise(x*2.07+70.)+.14*noise(x*4.37-37.);}
float band(float x,float s){return 1.-smoothstep(.1*s,s,abs(x));}
vec3 decode(vec3 x){return pow(max(x,vec3(0.)),vec3(2.2));}
vec3 encode(vec3 x){return pow(max(x,vec3(0.)),vec3(1./2.2));}
void main(){
    vec4 point=texture(posField,uv);
    vec3 p=point.xyz;
    int piece=int(point.w+.5);
    vec2 px=vec2(uv.x,1.-uv.y)*4096.;
    bool ornament=(piece==0 && !skin);
    // The small interlocked ornaments reuse local UV cells and cannot use unique world positions.
    if(ornament)p=vec3(uv*1.46,.87+.23*uv.y);
    bool sleeve=piece==4||piece==5;
    bool skirt=piece==1||piece==2;
    bool veil=piece==6||piece==11;
    bool cuff=piece==5;
    bool banding=piece==7||piece==8||piece==9||piece==10;
    vec4 weave=texture(fiberTex,uv);
    vec3 packedR4=texture(ormTex,uv).rgb;
    vec3 old=decode(texture(oldTex,uv).rgb);
    vec3 clean=decode(texture(dryTex,uv).rgb);
    vec3 n=normalize(2.*texture(normalTex,uv).xyz-1.);
    float dryR=texture(dryRM,uv).r;
    float cv=texture(cavityTex,uv).r;
    float metal=packedR4.b;
    float ao=packedR4.r;
    if(skin){weave=vec4(0.);dryR=packedR4.g;cv=ao;}
    float brass=skin?0.:smoothstep(.18,.76,metal);
    float z=p.z;
    float cloud=fb(p*6.3+75.);
    float blotch=fb(p*37.8-49.);
    float fleck=noise(p*348.);
    float grain=hash(vec3(floor(px),9.));
    float track=fb(p*vec3(96.,96.,8.)+.46*blotch);
    float thread=fb(p*vec3(372.,372.,29.)+.63*cloud+.41*track);
    float cracks=sat((1.-cv)*1.95+(1.-ao)*.61);
    // Wicking and soluble residue at two different levels. Across all fabric panels the
    // same 3D functions are used for the meniscus and capillary staining.
    float tide=z-.408-.221*(cloud-.5)-.115*(blotch-.5)-.065*(track-.5)-.018*(fleck-.5);
    float submerged=1.-smoothstep(-.232,.071,tide);
    float ring=band(tide-.013,.019)+.48*band(tide-.047,.007);
    float runoff=smoothstep(.45,.76,.50*track+.32*thread+.18*blotch+.065*cracks);
    float splash=smoothstep(.59,.79,.36*fleck+.28*blotch+.25*track+.11*grain);
    float folds=sat(.71*cracks+.23*thread+.26*blotch);
    float ax=abs(p.x);
    float ankle=1.-smoothstep(.13,.46,z);
    float wrist=smoothstep(.31,.34,ax)*(1.-smoothstep(.915,1.04,z));
    float head=smoothstep(1.56,1.68,z);
    float face=skin?head*(1.-smoothstep(.035,.074,ax))*(1.-smoothstep(-.040,.02,p.y)):0.;
    float eyes=face*band(z-1.763,.048);
    float wet=skin?(.12+.66*ankle+.43*wrist+.21*runoff+.15*head*track)*(1.-.95*eyes):
        (.15+.15*folds+.38*runoff+.14*cloud+.052*splash);
    if(skirt)wet+=.07+.52*submerged;
    if(sleeve)wet+=.06+.26*(1.-smoothstep(.76,1.145,z))+.30*submerged;
    if(veil)wet+=.15*(1.-smoothstep(.9,1.65,z));
    if(banding)wet*=.8;
    if(cuff)wet+=.13;
    if(ornament)wet=.21+.32*runoff+.2*blotch;
    wet=sat(max(wet, .91*weave.r));
    // Localized soluble crust, ochre sediment, dark organic matter and corroded brass.
    float edge=skirt||sleeve?1.:.1;
    float low=skin?ankle:submerged*edge;
    float grit=smoothstep(.39,.82,.35*track+.25*fleck+.25*blotch+.15*grain+.075*cracks);
    float salt=sat(ring*edge*(.22+.62*fleck+.33*grain)+.40*weave.a*grit+.16*splash*cracks)*(1.-brass);
    float silt=sat((low*.69+.13*folds+.094*runoff+.20*splash+.18*float(cuff))*grit)*(1.-brass);
    float oxid=sat(brass*smoothstep(.47,.775,.45*blotch+.28*fleck+.12*grain+.15*cloud+.14*cracks));
    float moss=sat(smoothstep(.50,.80,.36*blotch+.31*cloud+.24*fleck+.09*grain+.18*cracks)*low*.59+weave.g*.34);
    float wear=sat((.08+.37*float(banding||cuff)+.31*brass+.19*low)*(.32+.68*grain)*
                      smoothstep(.53,.81,.46*thread+.32*fleck+.22*grain));
    if(skin){
        salt*=.22*ankle;silt*=.56*ankle+.30*wrist;oxid=0.;moss*=.17;wear=0.;
    }
    vec3 base=mix(clean,old,water*.93);
    float absorbed=sat(wet-.78*weave.r)*water;
    vec3 wetDye=skin?vec3(.83,.921,.936):vec3(.478,.591,.607);
    base*=mix(vec3(1.),wetDye,absorbed*(1.-brass));
    if(skin){
        // Cool terminal circulation, avoid the pupils and the original marbling on the face.
        base*=mix(vec3(1.),vec3(.75,.858,.961),age*sat(.61*ankle+.79*wrist+.14*head*(1.-face)));
    }
    vec3 muck=mix(vec3(.049,.036,.020),vec3(.107,.074,.031),cloud)*(.64+.69*fleck);
    base=mix(base, muck*(1.-wet*water*.53),age*silt*.83);
    base=mix(base,vec3(.028,.044,.019)*(.53+fleck),age*moss*.74);
    base=mix(base,vec3(.036,.100,.083)*(.56+.84*fleck),age*oxid*.86);
    base=mix(base,vec3(.52,.475,.331),age*salt*(.44-.24*wet*water));
    base=mix(base,mix(vec3(.56,.506,.39),vec3(.67,.418,.179),brass),age*wear*.54);
    float rough=mix(dryR,packedR4.g,water);
    float film=sat(wet*wet*1.06+runoff*.33+smoothstep(.63,.89,thread)*.14)*(1.-eyes);
    float target=skin?.233:mix(.282,.208,brass);
    rough=mix(rough,min(rough,target+.09*(fleck-.45)),water*sat(.17*wet+.68*film));
    rough+=age*((.105*salt+.13*silt+.19*oxid+.08*moss)*(1.-.52*water*wet)-.088*wear*brass);
    rough=clamp(rough,.103,.985);
    metal*=1.-age*sat(.87*oxid+.21*silt+.45*salt);
    ao*=1.-age*(.075*silt+.048*oxid+.037*moss);
    // Smooth raised fibres under a water film, retain R4 broad baked folds and iris.
    vec2 g=vec2(grain,hash(vec3(floor(px),23.)))-.5;
    float relief=.15*salt+.094*silt+.078*oxid+.048*moss;
    n.xy*=1.-water*film*(skin?.064:.14);
    n.xy+=g*age*relief;
    float ridge=runoff*.062+splash*.018;
    vec2 gradient=vec2(dFdx(ridge),dFdy(ridge));
    n.xy-=clamp(gradient,vec2(-.035),vec2(.035))*water*wet;
    bc=vec4(encode(base),1.);
    orm=vec4(ao,rough,metal,sat(cv-age*.091*relief));
    normalGL=vec4(normalize(n)*.5+.5,1.);
    deposit=vec4(silt,salt,oxid,wear);
    fabric=vec4(wet,max(weave.g,moss),weave.b*(1.-.70*sat(wet-.77*weave.r)),max(weave.a,sat(ring)*edge));
    f0=vec4(mix(vec3(mix(.041,.022,film*water)),base,metal),film);
}
