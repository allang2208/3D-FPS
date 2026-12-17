// Unit quad along X. A single material shades the thread, travelling crest and two wisps.
float u = saturate(LocalPos.x * .01 + .5);
float v = LocalPos.y * .02;
float life = saturate(Phase);
float head = min(1.20,life * 3.1 + .035);
float d = head - u;
float launch = smoothstep(-.11,.018,d);
float edge = smoothstep(0.,.036,u) * smoothstep(0.,.043,1.-u);
float wake = exp2(-max(0.,d)*2.65);
float crest = exp2(-d*d*142.);
float thin = lerp(.087,.16,wake);
float y = abs(v) / max(thin, fwidth(v)*.45);
float core = exp2(-1.65*y*y);
float aura = exp2(-v*v*6.8);
float wave = (u*2.5 - life*2.35 + Variety)*6.283185;
float braid = .30*sin(wave)*sin(3.141593*u);
float strand = exp2(-355.*(v-braid)*(v-braid)) + .6*exp2(-405.*(v+braid)*(v+braid));
float3 rose = float3(1.,.023,.225);
float3 pearl = float3(1.,.52,.66);
float3 col = rose * (.26*aura + .3*strand*wake) + lerp(rose,pearl,.40+.5*crest)*core*(1.26+crest);
col += float3(1.,.10,.31) * aura * crest * .48;
// A quiet centre leaves the sight picture readable even during overlapping chains.
float aim = smoothstep(.012,.064,length((Viewport.xy-.5)*float2(1.5,1.)));
float alpha = Strength*edge*(.21+.79*launch)*(.52+.48*wake)*lerp(.28,1.,aim);
return float4(col * 1.82 / max(Eye,.01), saturate(alpha));
