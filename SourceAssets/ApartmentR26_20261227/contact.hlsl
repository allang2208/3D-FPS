// One weathering sample per pixel, no new dynamic lights or screen-space overlays.
// All finishing is driven by baked contact coordinates and the original physical material type.
float id=floor(K*16.0);
float outer=saturate((F.x-.04)*1.41);
float touch=saturate((.973-F.y)*1.09);
float gloss=touch*(.22+.78*W.g);
float grit=(W.b-.5);
float gritMask=smoothstep(.57,.83,W.b);
float cut=saturate(1.66*W.r-.055);
float oxide=(1.-touch)*gritMask;
float clear=R;
float gain=1.;
float metal=M;
if(id<3. || id==4.){
    float burnish=(gloss+.22*outer)*Amount;
    float silver=outer*smoothstep(.41,.7,W.b)*(.086+.67*cut);
    float brush=cut*(.27+.9*touch+.53*outer);
    float loss=saturate(silver+.27*brush);
    gain+=.235*burnish+.231*brush+.129*grit-.19*oxide;
    clear+=.135*oxide-.106*burnish+.151*brush-.041*outer;
    metal=saturate(M*(id==0.?.89:.866)+loss*(1.-M)*.81);
    if(id==0.)gain+=outer*.15+.045*W.g;
}
else if(id==6.||id==12.||id==5.||id==3.||id==11.){
    float fabric=(id==6.||id==12.)?1.:0.;
    float nap=(.86+.29*W.g+.135*grit);
    gain=nap*(1.+.15*outer+.18*touch*grit+.068*cut);
    clear+=.057*grit-.153*gloss*Amount*(1.-.52*fabric)+.069*oxide;
    if(id==5.||id==11.)gain*=1.-.154*gloss+.165*cut;
}
else if(id==7.||id==8.||id==13.){
    gain+=.093*grit+.046*cut-.037*oxide;
    clear+=.099*grit*gloss+.18*cut*outer+.076*oxide-.042*gloss;
}
else {
    gain+=.119*grit+.056*outer;
    clear+=.071*grit-.04*gloss;
}
return float3(gain,clamp(clear,.127,.97),metal);
