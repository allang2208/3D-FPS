// UV.x is length along the stroke. UV.y spans its camera-facing halo.
// Data.x is the envelope of this particular fork. Data.y selects the line class.
float t = saturate(ArcUV.x);
float x = abs(ArcUV.y * 2.0 - 1.0);
float energy = max(0.0, Stroke.x);
float role = Stroke.y;
float3 violet = float3(.195, .105, .86);
float3 lavender = float3(.47, .39, 1.0);
float3 hot = float3(.91, .91, 1.0);
float3 radiance;
if (role > 2.5)
{
    // Tiny contact spark with a much broader, dim falloff on the metal.
    float r = length(ArcUV * 2.0 - 1.0);
    radiance = violet * .27 * exp2(-6.8*r*r) + lavender * .9 * exp2(-42.*r*r)
             + hot * 6.5 * exp2(-420.*r*r);
    radiance *= 1.0-smoothstep(.73,1.0,r);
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
    float corona = exp2(-46.*x*x);
    float haze = exp2(-6.8*x*x);
    float filament = .89+.11*sin(83.*t + sin(27.*t+Clock*9.)*2.8 - Clock*29.);
    float bead = 1.-smoothstep(.0,.095,abs(t-frac(Clock*3.4+role*.233)));
    float edge = 1.-smoothstep(.90,1.,t);
    edge *= lerp(smoothstep(.0,.045,t),1.,branch);
    radiance = hot * core * (8.4+bead*4.3) * filament
             + lavender * corona * (1.25+.55*bead)*taper
             + violet * haze * .225 * taper;
    radiance *= edge * (1.-smoothstep(.79,1.,x));
}
return radiance * energy / max(Exposure,.001);
