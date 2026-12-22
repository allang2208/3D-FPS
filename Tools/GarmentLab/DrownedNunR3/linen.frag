#version 330
// Per-island tailoring coordinates, measured scans and layered weathering. No albedo lighting.
in vec2 uv;
layout(location=0) out vec4 paint;
layout(location=1) out vec4 nr;
layout(location=2) out vec4 ormc;
layout(location=3) out vec4 fabric;
layout(location=4) out vec4 dry;
layout(location=5) out vec4 shaderdata;
layout(location=6) out float relief;
uniform sampler2D diffuseTex,normalTex,occlusionTex,roughTex,heightTex,cavityTex;
uniform sampler2D contactField;
uniform sampler2D sculptField;
uniform vec2 span,texels;
uniform float pad;
uniform int kind;
uniform float seed;
const float PI=3.14159265;
float sat(float x){return clamp(x,0.,1.);}
float rnd(vec2 p){vec3 q=fract(vec3(p.xyx)*vec3(.1031,.1030,.0973)); q+=dot(q,q.yzx+33.33);return fract((q.x+q.y)*q.z);}
float rand(vec2 p){return rnd(p);}
vec2 rand2(vec2 p){return vec2(rnd(p),rnd(p+19.23));}
// INSERT_NODE
float noise(vec2 u){vec2 i=floor(u),f=fract(u);f=f*f*(3.-2.*f);return mix(mix(rnd(i),rnd(i+vec2(1,0)),f.x),mix(rnd(i+vec2(0,1)),rnd(i+1.),f.x),f.y);}
float fb(vec2 p){
    return .51*noise(p)+.264*noise(p*2.01+8.)+.139*noise(p*4.18+22.)+.062*noise(p*8.41+4.)+.025*noise(p*17.13+5.);
}
float cut(float x,float width){return 1.-smoothstep(.0,width,abs(x));}
float pit(float x,float r){float a=x/r;return exp(-a*a);}
float stitch(float d,float x){
    float k=fract(x/.0042);
    return cut(d,.00086)*smoothstep(.0,.19,k)*(1.-smoothstep(.72,.97,k));
}
vec4 hem(vec2 st){
    vec2 cm=st*span;
    float sx=min(st.x,1.-st.x)*span.x;
    float sy=(1.-st.y)*span.y;
    float np=fb(cm*6.+seed)-.5;
    bool openEdge=kind==5||kind==10;
    bool braid=kind==4||kind==5||kind==6||kind==7||kind==8||kind==9||kind==10;
    float edge=openEdge?min(sx,sy):sy;
    if(kind==7||kind==8||kind==6)edge=min(edge,cm.y);
    float along=openEdge&&sx<sy?cm.y:cm.x;
    float thread=braid?.010:.005;
    float d=edge+.00042*np;
    float ridge=pit(d-.002,.0015)+.5*pit(d-thread,.0012);
    float stitchline=stitch(d-.004,along)+stitch(d-thread-.002,along+.0021);
    float seam=0.;
    float count=(kind<3)?8.:(kind==3||kind==5||kind==10)?4.:(kind==4?2.:0.);
    if(count>0.){
        float dist=abs(fract(st.x*count+.5)-.5)*span.x/count;
        seam=pit(dist,.00145)-.64*pit(dist-.0024,.0014)+stitch(dist-.0037,cm.y);
    }
    float strip=0.;
    if(braid){
        float scallop=.006+.0012*sin(along*701.);
        strip= .78*cut(d-.002,.0016)+cut(d-.009,.0012)+.77*cut(d-scallop,.00086)+.44*stitchline;
        if(kind==7||kind==6)strip*=.37;
    }
    float worn=kind<2||kind==3?1.:.05;
    return vec4((ridge+.82*stitchline+.33*seam)*(1.-worn*smoothstep(.77,.99,st.y)),strip,stitchline,seam);
}
float micro(vec2 st){
    vec2 p=span*st;
    float phase=1.4*fb(p*vec2(39.,9.)+seed);
    float x=p.x+.0035*noise(p*8.+seed)+.004*noise(p*vec2(21,4));
    float y=p.y+.0027*noise(p*vec2(3,24));
    return (kind>=11?.07:1.)*(.25*sin(338.*x+phase)*sin(97.*y+phase)+
        .32*(fb(vec2(x*149.,y*21.)+seed)-.5)+.12*sin(x*895.+5.*sin(23.*y))+
        .065*sin(1221.*y+.9*phase)*noise(p*29.));
}
void main(){
    vec2 st=clamp((vec2(uv.x,1.-uv.y)*texels-pad-.5)/(texels-2.*pad-1.),vec2(0.),vec2(1.));
    vec2 p=st*span;
    bool jewelry=kind>=11&&kind<=13;
    float t=st.y;
    vec2 u=vec2(p.x,-p.y)+vec2(seed*.86,seed*.41);
    vec2 xy=u+vec2(.002*noise(u*6.),.0018*noise(u*6.+4.));
    vec3 scan=texture(diffuseTex,xy).rgb;
    float lightness=dot(scan,vec3(.24,.63,.13));
    float value=clamp(lightness/max(.003,dot(textureLod(diffuseTex,xy,8.).rgb,vec3(.24,.63,.13))),.79,1.24);
    float fiber=texture(heightTex,xy).r-.5;
    vec2 tangent=texture(normalTex,xy).rg*2.-1.;
    float rough=texture(roughTex,xy).r;
    float ao=texture(occlusionTex,xy).r;
    float cavity=texture(cavityTex,xy).r;
    vec4 seams=hem(st);
    float cloud=fb(p*5.9+seed);
    float patina=fb(p*39.+seed);
    float granule=fb(p*246.+seed);
    float grit=rnd(floor(st*texels+seed*12.));
    float wash=fb(p*vec2(32.,5.7)+13.7);
    float drips=fb(p*vec2(174.,11.3)+.5*wash+seed);
    float trough=smoothstep(.37,.91,patina+.26*(cloud-.5));
    float speck=smoothstep(.68,.92,granule+.12*(grit-.5));
    float v=t+.32*(cloud-.5)+.29*(wash-.5)+.20*(drips-.5)+.105*(granule-.5);
    float w0=kind==0?.665:kind==1?.748:kind==3?.817:kind==10?.82:kind==5?.955:1.2;
    float moisture=smoothstep(w0-.075,w0+.25,v);
    float waterline=pit(v-w0-.08,.023);
    float stain=smoothstep(w0-.30,w0+.16,v)*(.23+.77*patina);
    float moss=smoothstep(.60,.845,patina*.42+granule*.32+grit*.09+.31*drips)*smoothstep(.64,.985,v);
    if(kind==4||kind==6||kind==7||kind==8||kind==9){moisture*=.23;stain*=.44;moss=0.;}
    if(kind==5){moisture*=.49;moss*=.25;}
    vec3 base=kind==0?vec3(.819,.785,.704):kind==1?vec3(.859,.827,.754):
        kind==3?vec3(.849,.81,.739):kind==8?vec3(.680,.604,.482):
        kind==10?vec3(.781,.741,.658):vec3(.886,.862,.807);
    base*=1.+.137*(cloud-.5)+.12*(wash-.5)+.12*(patina-.5)+.047*(grit-.5);
    vec3 fibers=random_weave(fract(xy*18.),vec2(28.,24.),vec2(.934,.946),1.,.116,.832);
    float weft=fibers.x-.66;
    base*=mix(1.,value,.58);
    base*=.978+.075*weft+.048*(drips-.5);
    base-=vec3(.146,.165,.185)*smoothstep(.64,.94,patina*.57+drips*.25+cloud*.18+.09*grit);
    if(kind==5||kind==10)base*=vec3(.924,.90,.874);
    if(kind==6||kind==9||kind==7)base*=.93;
    base-=trough*vec3(.038,.047,.061)+speck*vec3(.091,.104,.112);
    float siltline=smoothstep(.47,.87,.47*wash+.34*cloud+.185*granule+.118*grit)*smoothstep(.02,.95,t);
    base-=siltline*vec3(.143,.162,.176);
    base=mix(base,vec3(.384,.317,.207),stain*.75);
    base-=vec3(.022,.016,.012)*seams.w;
    base+=vec3(.074,.066,.058)*seams.z;
    vec3 clean=base;
    base=mix(base,base*vec3(.365,.423,.385),moisture);
    base=mix(base,vec3(.117,.125,.101)+.19*granule,moisture*stain);
    base+=waterline*vec3(.051,.041,.025);
    base=mix(base,vec3(.329,.35,.166)*(.45+granule+grit*.22),moss);
    float lichen=smoothstep(.65,.875,noise(p*vec2(139.,157.))*.34+.27*granule+.26*patina+.12*grit+.10*cloud);
    base=mix(base,vec3(.37,.392,.163)*(.58+granule),lichen*moisture*.79);
    float rm=clamp(.774+.21*(rough-.47)+.07*(patina-.5)+.04*(grit-.5),.665,.923);
    float dryrough=rm;
    rm=clamp(rm-moisture*(.204+.127*granule)+.095*moss,.41,.91);
    float metal=0.;
    float fuzz=.61*(1.-.81*moisture)*(.75+.28*granule);
    float h=.46+fiber*.45+micro(st)*.18+seams.x*.12+.058*(granule-.5);
    vec2 ex=vec2(.00038/span.x,0),ey=vec2(0,.00038/span.y);
    vec2 dd=vec2(micro(st+ex)-micro(st-ex),micro(st-ey)-micro(st+ey))*.21;
    dd+=vec2(hem(st+ex).x-hem(st-ex).x,hem(st-ey).x-hem(st+ey).x)*.44;
    vec2 n=tangent*.79-dd+vec2(grit-.5,rnd(p*695.)-.5)*.037;
    n+=.037*vec2(weft,fibers.y-.45);
    float motif=clamp(seams.y*(1.15-.32*patina),0.,1.);
    if(kind>=11){
        motif=0.;fuzz=.08;moisture=0.;moss=0.;waterline=0.;
        if(kind==11||kind==13){
            base=(kind==11?vec3(.55,.386,.199):vec3(.75,.586,.331))*(.52+.91*patina+.16*grit);
            float oxide=smoothstep(.648,.838,granule*.47+cloud*.42+.19*grit);
            base=mix(base,vec3(.14,.222,.179),oxide*.81);
            metal=.89-.57*oxide;rm=.352+.18*patina+.14*oxide;n=n*.12+vec2(grit-.5,granule-.5)*.15;
        }else if(kind==12){
            base=vec3(.101,.081,.069)+granule*.052;rm=.239+.105*patina;metal=.09;n*=.05;
        }else if(kind==14){
            float rib=.5+.5*cos(6.283185*(st.x*83.+sin(st.y*18.)));
            base=vec3(.697,.522,.282)*(.62+.34*patina+.27*rib);metal=.56;rm=.448+.087*rib;n+=.12*(rib-.5);
        }else if(kind==15){base=vec3(.148,.103,.069)*(.83+granule*.38);rm=.67;}
        else if(kind==16){base=vec3(.186,.193,.134)*(.46+granule*1.21);rm=.65;}
        else if(kind==17){base=mix(vec3(.943,.903,.816),vec3(.811,.522,.135),smoothstep(.40,.96,t)*pit(st.x-.5,.13));base*=.90+.17*granule+.025*sin(45.*st.x+6.*t);rm=.549+.148*patina;n*=.27;}
        else {base=vec3(.324,.367,.181)*(.53+granule);rm=.661;metal=.05;}
        if(jewelry){h=.488+granule*.024;ao=1.;cavity=1.;}
        clean=base;dryrough=rm;
    }
    vec3 metalThread=vec3(.70,.539,.314)*(.73+.54*granule+.11*grit);
    base=mix(base,metalThread,motif);
    clean=mix(clean,metalThread,motif);
    metal=mix(metal,.59,motif);rm=mix(rm,.472,motif);
    float occlusion=mix(1.,ao,.63)*(1.-.039*trough-.04*max(0.,-seams.w));
    vec2 local=uv*texels;
    vec2 texel=gl_FragCoord.xy-local+clamp(local,vec2(pad+1.),texels-pad-1.);
    occlusion*=texture(contactField,texel/4096.).r;
    vec4 loft=texture(sculptField,texel/4096.);
    n+=loft.xy/max(.5,loft.z);
    h+=loft.w*84.;
    float fissure=smoothstep(.0003,.0023,-loft.w);
    cavity*=1.-.21*fissure;
    occlusion*=1.-.17*fissure;
    rm+=.022*fissure;
    paint=vec4(base,1.);
    nr=vec4(normalize(vec3(n,1.))*.5+.5,1.);
    ormc=vec4(occlusion,rm,metal,cavity);
    fabric=vec4(moisture,moss,fuzz,waterline);
    dry=vec4(clean,mix(dryrough,.47,motif));
    shaderdata=vec4(mix(vec3(.041),pow(sat(base.r)*vec3(1.,base.g/max(base.r,.001),base.b/max(base.r,.001)),vec3(2.2)),metal),jewelry?1.:kind==5?.27:.62);
    relief=sat(h);
}
