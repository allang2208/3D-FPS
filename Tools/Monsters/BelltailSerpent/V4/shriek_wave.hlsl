// Pressure.x = signed travel cycles, .y = envelope, .z = charging.
// The UV seam on the outer surface uses integer angular harmonics.
float inner = step(1.5, Field.x);
float x = saturate(Field.x - 2.0 * inner);
float a = Field.y * 6.2831853;
float phase = Pressure.x;
float gain = saturate(Pressure.y);
float charge = saturate(Pressure.z);
float taper = smoothstep(.012, .074, x) * (1 - smoothstep(.84, 1, x));
taper *= lerp(1, .48 * smoothstep(0, .22, min(Field.y, 1 - Field.y)), inner);
taper *= smoothstep(16, 62, EyeDistance);

// A narrow brass crest, a trailing doublet and broken verdigris overtones.
float drift = sin(5*a + 4*x - 1.7*phase);
float beat = sin(13*a - 6*x + 2.3*phase);
float grain = sin(31*a + 2.2*drift - 9*x);
float ripple = .029*drift + .016*beat + .006*grain;
float u = x * lerp(3.16, 1.72, charge) - phase + ripple + .23*inner;
float w = clamp(fwidth(u), .007, .16);
float crest = abs(frac(u + .5) - .5);
float core = 1 - smoothstep(.008, .031 + w, crest);
core *= .06 / (.06 + w);
float shoulder = exp2(-75 * crest * crest);
float echo = abs(frac(u + .665 + .026*beat) - .5);
float twin = (1 - smoothstep(.006, .018 + w, echo)) * saturate(.48 + .52*drift + .22*grain);
float streak = saturate((grain + .32*beat - .81) * 2.6) * (1 - smoothstep(.12, .44, echo));
float shine = .81 + .12*beat + .07*grain;
float intensity = (.59*core + .18*shoulder + .27*twin + .105*streak) * shine;
float3 bronze = lerp(float3(1.38, .48, .095), float3(3.3, 2.16, .83), core);
float3 color = lerp(bronze, float3(.22, 1.03, .84), saturate(.67*inner + .58*twin));
return float4(color, saturate(gain * taper * intensity));
