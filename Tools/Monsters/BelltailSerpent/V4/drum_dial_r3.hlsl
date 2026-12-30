// Suspended bronze astrolabe. Pulse = seconds from impact, opened, chain, result (-1/0/1/2).
// Style = spell clock, zero-based beat, visibility, age of the current response.
// Use the same world-space basis as the plane so that the gems are always upright.
float3 offset=AbsPos.xyz-Lens.xyz;
float2 p=float2(dot(offset,Across.xyz),dot(offset,Above.xyz))*Lens.w;
float r=length(p);
float a=atan2(p.x,p.y+1.e-6);
float tau=6.283185307;
float turn=a/tau;
float aa=clamp(fwidth(r),.0016,.023);
float opened=Pulse.y;
float success=step(.5,Pulse.w);
float broken=step(1.5,Pulse.w);
float failed=step(Pulse.w,-.5);
float t=Style.x;
float hit=exp2(-7.*Style.w)*success;
float beat=exp2(-15.*abs(Pulse.x));
float follow=smoothstep(-.60,-.25,Pulse.x)*(1.-smoothstep(.24,.34,Pulse.x));
float readiness=(.32+.68*follow)*(1.-success)*(1.-failed);
float3 brass=float3(1.08,.475,.105);
float3 gold=float3(2.8,1.44,.26);
float3 ivory=float3(3.1,2.72,1.42);
float3 jade=float3(.095,2.4,1.87);
float3 cold=float3(.76,3.0,2.28);
float3 tint=lerp(lerp(brass,gold,opened),jade,success);
float3 hot=lerp(ivory,cold,success);
tint=lerp(tint,float3(.85,.14,.045),failed*.60);
// A fine negative keyline under the gilded rim remains readable against pale stone.
float enamel=smoothstep(.541,.57,r)*(1.-smoothstep(.727,.748,r));
float bezel=abs(r-.654);
float edges=min(abs(r-.56),abs(r-.737));
float fillet=1.-smoothstep(.003,.006+aa,edges);
float track=1.-smoothstep(.004,.010+aa,bezel);
float minute=abs(frac(turn*60.+.5)-.5);
float hour=abs(frac(turn*12.+.5)-.5);
float ticks=(1.-smoothstep(.057,.095+aa*6.,minute))*(1.-smoothstep(.017,.022+aa,abs(r-.691)));
ticks+= (1.-smoothstep(.022,.044+aa,hour))*(1.-smoothstep(.033,.043+aa,abs(r-.69)));
float braid=abs(abs(r-.605)-.020*abs(sin(a*12.+t*1.4)));
float fine=1.-smoothstep(.002,.004+aa,braid);
// Ten inset markers consume one segment per beat. The current one burns white.
float u=frac(turn+.05)*10.;
float cell=floor(u);
float arc=(1.-smoothstep(.405,.458,abs(frac(u)-.5)))*(1.-smoothstep(.009,.013+aa,abs(r-.775)));
float current=1.-step(.5,abs(cell-Style.y));
float lit=step(Style.y,cell);
float progress=arc*(.18+.49*lit+.6*current);
// Three inward arrowheads lock when the bronze can be struck. No screen-space flash.
float sector=frac(turn*3.+.5)-.5;
float pointerR=.567+.089*(1.-follow)-.039*opened;
float tri=abs(r-pointerR-1.38*abs(sector));
float spear=(1.-smoothstep(.009,.015+aa,tri))*(1.-smoothstep(.049,.079,abs(sector)));
float thorn=abs(frac(turn*12.+.5)-.5);
float leaf=abs(abs(r-.838)*12.+thorn*4.8-1.);
float petal=(1.-smoothstep(.042,.108+aa*9.,leaf))*smoothstep(.766,.789,r);
float rays=pow(saturate(.5+.5*cos(12.*a)),22.)*exp2(-21.*abs(r-.822));
float glow=exp2(-16.*bezel)+.37*exp2(-15.*abs(r-.776));
float shimmer=pow(saturate(.5+.5*cos(2.*a-2.8*t)),9.);
float wakeR=lerp(.65,.971,saturate(Style.w*2.15));
float echo=success*exp2(-85.*abs(r-wakeR))*saturate(1.-Style.w*1.75);
float fade=.42+.50*readiness+.5*opened+.18*beat+hit*.53;
float ornament=.61*fillet+.72*track+.45*ticks+.44*fine+.66*progress+.64*petal;
float3 rgb=float3(.027,.015,.008)*enamel+tint*fade*(ornament+.35*glow+.64*rays+.80*echo);
rgb+=hot*(spear*(.35+opened+hit)+.58*current*arc+shimmer*(fillet+.48*petal)*.64+echo*.72);
float alpha=enamel*.49+ornament*fade+spear*(.63+.33*opened)+.36*glow*fade+.8*echo+.36*rays;
// Three faceted sockets under the bell. Keep successes visible between windows.
[unroll] for(int i=0;i<3;++i)
{
    float2 q=p-float2((float(i)-1.)*.224,-.68+.039*abs(float(i)-1.));
    float d=abs(q.x)*1.08+abs(q.y)*.88;
    float filled=step(float(i)+.5,Pulse.z);
    float nextGem=1.-step(.45,abs(float(i)-Pulse.z));
    float outline=1.-smoothstep(.005,.011+aa,abs(d-.092));
    float socket=1.-smoothstep(.094,.102+aa,d);
    float gem=1.-smoothstep(.060,.067+aa,d);
    float facet=.61+.27*step(0.,q.y)+.27*step(q.x,0.);
    float star=exp2(-50.*min(abs(q.x),abs(q.y))-16.*length(q));
    float3 jewel=lerp(float3(.083,.047,.016)+gold*.38*nextGem*opened,jade*facet,filled);
    rgb=lerp(rgb,float3(.017,.019,.027)+jewel*gem+lerp(brass,cold,filled)*outline,socket);
    rgb+=hot*star*(filled*.87+nextGem*opened*.51);
    alpha=max(alpha,socket*.99+star*filled);
}
float motes=smoothstep(.91,.997,cos(a*53.+4.*sin(7.*a+t)+t*1.8))*exp2(-83.*abs(r-(.854+.062*sin(11.*a-3.*t))));
rgb+=hot*motes*(.39+hit+broken);
alpha+=motes*.85;
return float4(rgb,saturate(alpha)*Style.z*(1.-smoothstep(.958,.998,r))*smoothstep(30.,110.,EyeDistance));
