// A truncated strip and a camera-facing bead share one translucent ISM batch.
// Positive phase: flight 0..1, residual 1..2. Negative values encode the bead.
float2 p = LocalPos.xy * .02;
float stage = Phase < 0. ? -Phase - 1. : Phase;
float fly = saturate(stage);
float fade = saturate(stage - 1.);
float seed = Variety * 6.2831853;
float3 rose = float3(1., .012, .215);
float3 orchid = float3(.97, .073, .49);
float3 blush = float3(1., .47, .71);
float3 pearl = float3(1., .87, .89);
float centre = length((Viewport.xy-.5)*float2(1.5,1.));
float gain = Strength * lerp(.43,1.,smoothstep(.007,.044,centre));
float exposure = rcp(max(.01, Eye));
float2 footprint = min(.35, fwidth(p));
if (Phase < 0.)
{
    // Hot seed with a faceted flare and a short-lived expanding ripple on arrival.
    float r = length(p);
    float edge = 1. - smoothstep(.77,1.,r);
    float a = seed + .64 * stage;
    float2 q = abs(float2(dot(p,float2(cos(a),sin(a))), dot(p,float2(-sin(a),cos(a)))));
    float diamond = exp2(-11.*(q.x+q.y));
    float gleam = exp2(-36.*q.x-4.2*q.y) + .59*exp2(-5.7*q.x-42.*q.y);
    float inner = exp2(-86.*r*r);
    float glow = exp2(-6.7*r*r);
    float band = (r - .18 - 1.97*fade)/(.034+.4*footprint.x);
    float ripple = exp2(-band*band)*smoothstep(.001,.045,fade)*(1.-smoothstep(.1,.34,fade));
    float3 col = lerp(orchid,blush,saturate(.7*glow+.38*ripple));
    col = lerp(col,pearl,saturate(inner+diamond+.54*gleam));
    float opacity = saturate(.50*glow+.81*inner+.66*gleam+.69*ripple);
    return float4(col*(1.6+2.6*inner+1.13*gleam+.72*ripple)*exposure, saturate(gain*opacity*edge));
}
// U=1 is the moving head, never the unvisited part of the arc.
float u = saturate(p.x*.5+.5);
float v = p.y;
float d = abs(v);
float aa = min(.13, .49*footprint.y);
float edge = smoothstep(0.,.032,u)*(1.-smoothstep(.985,1.,u));
float wake = smoothstep(.025,.98,u);
float nose = exp2(-48.*(u-.97)*(u-.97))*(1.-smoothstep(0.,.22,fade));
float phase = 6.2831853*(u*(1.22+1.36*fly)-stage*1.8)+seed;
float span = sin(3.14159265*u);
float loop = .52*span*sin(phase);
float w = .74+.28*wake+.25*nose;
float spine = 1.-smoothstep(.047*w,.127*w+aa,d);
float rim = 1.-smoothstep(.105*w,.29*w+aa,d);
float halo = exp2(-4.8*v*v)*(1.-smoothstep(.65,.99,d));
float filWidth = .05+aa;
float2 thread = float2(v-loop,v+.84*loop)/filWidth;
float2 silk = exp2(-thread*thread);
float accents = (silk.x+.64*silk.y)*span;
float glints = pow(saturate(.5+.5*cos(2.6*phase+seed)),12.)*accents;
float tail = 1.-smoothstep(.0,.95,fade*(1.55-.69*u));
float sheen = .5+.5*sin(phase*1.6-5.*stage);
float3 color = lerp(rose,orchid,saturate(.16+.4*sheen+.53*accents));
color = lerp(color,blush,saturate(.15*rim+spine*(.25+.43*wake)+.68*glints));
color = lerp(color,pearl,.78*spine*nose);
float power = 1.29+.57*rim+.63*spine+.62*accents+1.52*nose+.95*glints;
float opacity = saturate(.24*halo+.51*rim+.42*spine+.48*accents+.28*glints);
return float4(color*power*exposure,saturate(gain*edge*tail*opacity*(.72+.28*wake)));
