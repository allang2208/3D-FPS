// Pulse = (seconds, brightness, resonance count 0..3, cue). UV.x=.75 is
// the raised crest at radius 100 cm. The wake has no second damage surface.
float t = Pulse.x;
float x = Ridge.x;
float a = Ridge.y * 6.2831853;
float broken = step(.5, Pulse.z);
float flute = sin(26*a - 8*t) * sin(11*a + 4*t);
float ripple = .5 + .5*cos(52*a + 6*x - 15*t);
float tip = exp2(-abs(x-.75)*49);
float body = exp2(-abs(x-.75)*11);
float wake = exp2(-abs(x-.29-.027*flute)*30);
float wisps = smoothstep(.34,.78, ripple + .25*flute);
float seam = smoothstep(.7,.96,cos(16*a + 3*t));
float dissolve = lerp(1., saturate(.72+flute+.4*ripple), broken);
float luminance = tip*2.2 + body*(.55+.35*ripple) + wake*(.25+.65*wisps);
float3 bronze = lerp(float3(1.05,.19,.035),float3(1.2,.64,.18),Pulse.w);
float3 tint = lerp(bronze,float3(.09,1.3,1.12),broken);
float3 core = lerp(float3(1.6,1.05,.42),float3(.72,1.65,1.48),broken);
float3 rgb = tint*luminance + core*tip*(1.+seam*.7+Pulse.z*.25);
float opacity = saturate(body*.84+tip+wake*(.3+.48*wisps));
opacity *= smoothstep(.0,.1,x)*(1.-smoothstep(.91,1.,x));
return float4(rgb, opacity*Pulse.y*dissolve*smoothstep(12.,55.,EyeDistance));
