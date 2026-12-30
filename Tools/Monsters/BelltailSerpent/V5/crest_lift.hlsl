// Vertical only. Keep the physical crest centred on its authoritative radius.
float band=floor(Field.x*.5);
float u=Field.x-band*2.;
float t=Motion.w;
float a=Motion.z*2.43+u*21.-t*9.;
float ripple=sin(a)+.52*cos(2.47*a+Field.y*3.8);
float lift=(2.+3.7*Motion.x)*ripple;
if(band<.5)lift*=.28+abs(Field.y-.5)*1.44;
else if(band>2.5 && band<3.5)
    lift=(26.+11.*sin(a)+9.*cos(a*2.1))*sin(saturate(Motion.x)*3.14159);
else if(band>1.5 && band<2.5)lift=Field.y*(11.+9.*ripple)*smoothstep(.06,.42,Motion.x);
return float3(0.,0.,lift);
