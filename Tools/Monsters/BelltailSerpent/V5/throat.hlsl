// Breath = continuous signed flow phase, gain, exhalation, vocal peak.
float band=floor(Field.x*.5);
float u=saturate(Field.x-band*2.);
float v=saturate(Field.y);
float heat=Breath.z;
float accent=Breath.w;
float3 jade=float3(.085,.79,.63);
float3 bronze=float3(2.36,.63,.09);
float3 pearl=float3(3.79,2.64,1.12);
float3 base=lerp(jade,bronze,heat);
float gain=Breath.y*smoothstep(16.,79.,EyeDistance);
if(band>1.5)
{
    float swirl=sin(u*18.8496-Breath.x)+.42*sin(u*43.982+.54*Breath.x);
    float rim=exp2(-6.6*abs(v-.35-.2*swirl));
    float seal=smoothstep(.0,.17,v)*(1.-smoothstep(.63,1.,v));
    return float4(lerp(base,pearl,heat*rim),gain*(.15+.48*accent)*seal*(.18+.82*rim));
}
float a=v*6.2831853;
float k=u*14.1-Breath.x+band*3.55;
float curl=sin(a*3.+.57*k)+.51*cos(5.*a-.78*k);
float detail=sin(11.*a+.91*k+curl)+.39*sin(19.*a-k);
float stria=pow(saturate(.46+.36*detail+.25*curl),3.);
float air=saturate(.31+.22*curl+.32*detail+.18*sin(a*8.+k+curl*2.));
float streak=exp2(-4.8*abs(v*2.-1.+.25*curl));
float shell=smoothstep(.002,.077,u)*(1.-smoothstep(.49,.999,u));
float jet=exp2(-5.7*u);
float train=exp2(-9.*abs(sin(k*.64+curl*.66)));
float3 tint=lerp(base,pearl,heat*saturate(.21*stria+.6*jet+.31*accent));
float density=.31*air+.33*stria+.53*jet+.16*train+.19*accent*air;
if(band>.5)density=(.45+.46*air)*streak*(.4+.6*stria);
return float4(tint*(.38+.42*stria+.43*jet+.26*accent),gain*shell*saturate(density));
