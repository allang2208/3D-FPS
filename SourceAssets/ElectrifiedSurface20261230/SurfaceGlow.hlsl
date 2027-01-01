// Same ribbon coordinates and filament profile as SurfaceDischarge.
// The corona is drawn explicitly because the player camera uses restrained bloom.
float t = saturate(ArcUV.x);
float x = abs(ArcUV.y * 2.0 - 1.0);
float energy = max(0.0, Stroke.x);
float role = Stroke.y;
float3 violet = float3(.235, .135, 1.0);
float3 lavender = float3(.47, .39, 1.0);
float3 hot = float3(.91, .91, 1.0);
float3 radiance;
if (role > 2.5)
{
    // The contact card is 2.4 times wider. Keep the pinprick diameter
    // while spreading only the low-energy violet penumbra over the blade.
    float r = length(ArcUV * 2.0 - 1.0);
    float d = r * 2.4;
    float halo = exp2(-5.8*r*r) * (1.0-smoothstep(.72,1.0,r));
    float3 spot = violet * .82 * exp2(-5.8*d*d) + lavender * 2.7 * exp2(-42.*d*d)
                + hot * 12.0 * exp2(-420.*d*d);
    radiance = spot + violet * .44 * halo;
}
else
{
    float branch = saturate(role);
    float taper = lerp(.22 + .78 * pow(saturate(4.*t*(1.-t)),.35),
                       .10 + .90 * pow(1.-t,.74), branch);
    float hair = lerp(.070,.048,branch) * taper;
    float pixel = min(.9,.48*fwidth(ArcUV.y*2.));
    float w = sqrt(hair*hair + pixel*pixel);
    float core = exp2(-1.8*x*x / max(w*w,1.e-6)) * hair/max(.001,w);
    float corona = exp2(-34.*x*x);
    float haze = exp2(-4.6*x*x)*(1.0-smoothstep(.68,1.0,x));
    float filament = .89+.11*sin(83.*t + sin(27.*t+Clock*9.)*2.8 - Clock*29.);
    float bead = 1.-smoothstep(.0,.095,abs(t-frac(Clock*3.4+role*.233)));
    float edge = 1.-smoothstep(.90,1.,t);
    edge *= lerp(smoothstep(.0,.045,t),1.,branch);
    radiance = hot * core * (13.0+bead*6.8) * filament
             + lavender * corona * (2.35+1.05*bead)*taper
             + violet * haze * (.78+.28*bead)*taper;
    radiance *= edge;
}
// Retain genuinely dark gaps. A gentle toe makes the weaker afterglow
// readable without lifting the entire sword or changing camera exposure.
float light = energy * (1.0 + .30 * (1.0-saturate(energy)));
return radiance * light / max(Exposure,.001);
