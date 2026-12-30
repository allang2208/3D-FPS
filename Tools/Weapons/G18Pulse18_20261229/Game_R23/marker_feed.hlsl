// The loader is a continuous-time rail; its two cuts are real carrier events.
// All lengths below are 1080p design pixels. Each hand has its own parameters.
struct FFeedInk
{
    float Cut(float distanceToEdge,float aa)
    {
        return 1.-smoothstep(-aa,aa,distanceToEdge);
    }
    float Bevel(float2 p,float2 h,float chamfer)
    {
        float2 q=abs(p)-h;
        return max(max(q.x,q.y),(q.x+q.y+chamfer)*.70710678);
    }
    void Layer(inout float4 dst,float3 rgb,float amount)
    {
        dst=lerp(dst,float4(rgb,1.),saturate(amount));
    }
};
FFeedInk ink;
float2 p=(UV-.5)*float2(WidthPx,20.);
float ax=abs(p.x),ay=abs(p.y);
float aa=clamp(.56*max(fwidth(p.x),fwidth(p.y)),.24,1.20);
float4 col=0.;
float w=WidthPx*.5-4.;
float h=w-9.;
float u=saturate((p.x+h)/(2.*h));
float amount=saturate(Travel);
float x=(2.*amount-1.)*h;
float tip=p.x-x;
float seatX=(2.*SeatAt-1.)*h;
float latchX=(2.*CloseAt-1.)*h;
float seated=smoothstep(SeatAt-.008,SeatAt+.008,amount);
float locked=smoothstep(CloseAt-.008,CloseAt+.008,amount);
float done=step(0.,ReadyAge);
float settle=done*(1.-smoothstep(.025,.165,ReadyAge));
float3 gold=float3(.571,.402,.162);
float3 pale=float3(.805,.651,.323);
float3 white=float3(.946,.99,1.);
float3 dark=float3(.004,.006,.009);
float3 light=lerp(Signal.rgb,float3(.35,.95,1.),.42*seated+.58*locked);
light=lerp(light,pale,done);

// Cut-steel frame with a narrow reflective lip and a recessed glass window.
float edge=ink.Bevel(p,float2(w,5.05),4.2);
float inner=ink.Bevel(p,float2(w-1.15,3.96),3.3);
float window=ink.Bevel(p,float2(h,2.80),1.30);
float underside=1.-smoothstep(-5.,-1.,p.y);
float face=1.-smoothstep(-2.8,2.8,p.y);
ink.Layer(col,dark,.43*exp2(-.42*max(0.,edge)*max(0.,edge)));
ink.Layer(col,dark,.92*ink.Cut(edge-.86,aa));
float3 steel=lerp(float3(.061,.069,.076),float3(.31,.32,.33),underside);
steel=lerp(steel,gold,.68*smoothstep(h-4.,w,ax)+.22*settle);
ink.Layer(col,steel,ink.Cut(edge,aa));
ink.Layer(col,dark,ink.Cut(inner,aa));
ink.Layer(col,lerp(float3(.012,.020,.024),float3(.061,.077,.084),face),ink.Cut(window,aa));

// The filled area advances continuously. Reflective needle and a short trail
// are driven by real progress, including the stagger before the second hand.
float glass=ink.Cut(window,aa);
float fill=ink.Cut(tip+.32*p.y,aa)*glass*step(.00001,amount);
float sheen=exp2(-.025*tip*tip);
float3 body=light*(.27+.47*face+.21*u)+white*.034*face;
body=lerp(body,light,.54*sheen);
ink.Layer(col,body,fill);
ink.Layer(col,white,fill*ink.Cut(abs(p.y+1.92)-.4,aa)*(.40+.33*sheen));
ink.Layer(col,light,.22*sheen*exp2(-.10*p.y*p.y)*(1.-done));
float lead=1.-smoothstep(.0,1.1,abs(tip+.32*p.y));
ink.Layer(col,white,glass*lead*(1.-done)*step(.001,amount));
float pin=ink.Bevel(float2(tip+.32*p.y,p.y),float2(.90,3.5),.56);
ink.Layer(col,white,ink.Cut(pin,aa)*step(.009,amount)*(1.-done));

// Shallow tick cuts above the rail: a single cue for insertion, a double
// cut for the collar catch. Nothing breaks up the charge into ammo pips.
float slotA=abs(p.x-seatX);
float slotB=abs(p.x-latchX);
float score=abs(abs(p.x-latchX)-1.35);
float notch=ink.Cut(abs(p.y+4.15)-1.48,aa);
float strikeA=exp2(-.16*slotA*slotA-4100.*(amount-SeatAt)*(amount-SeatAt));
float strikeB=exp2(-.16*slotB*slotB-4100.*(amount-CloseAt)*(amount-CloseAt));
ink.Layer(col,dark,notch*ink.Cut(min(slotA,score)-1.12,aa));
ink.Layer(col,lerp(pale,white,seated),notch*ink.Cut(slotA-.56,aa));
ink.Layer(col,lerp(pale,white,locked),notch*ink.Cut(score-.52,aa));
ink.Layer(col,light,(strikeA+strikeB)*.5*exp2(-.076*(p.y+3.)*(p.y+3.)));

// Two terminal contacts. On completion the destination lights and the
// specular reflection travels back along the rail as it fades.
float terminal=abs(ax-(w-5.))+ay;
float dest=step(0.,p.x);
float power=lerp(step(.004,amount),done,dest);
ink.Layer(col,lerp(gold,pale,power),ink.Cut(terminal-2.27,aa));
ink.Layer(col,dark,ink.Cut(terminal-1.41,aa));
ink.Layer(col,lerp(light,white,done),power*ink.Cut(terminal-1.04,aa));
float flareX=p.x-(w-5.);
float shine=exp2(-.053*flareX*flareX-.084*p.y*p.y);
float wipe=(u-1.+saturate(ReadyAge/.15));
ink.Layer(col,pale,settle*.51*shine);
ink.Layer(col,white,settle*saturate(shine+glass*.82*exp2(-57.*wipe*wipe)));
return float4(col.rgb/max(.0001,col.a),saturate(col.a));
