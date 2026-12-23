// Pane-relative engraving with a stable centre light and subdued, transmissive guides.
struct GlassInk
{
    float3 Shade(float4 etch, float style, float4 draw, float release)
    {
        int family = (int)round(style);
        float3 centreLight, guide;
        float3 rim = float3(.012,.014,.014);
        if (family == 7 || family == 10 || family == 11)
        {
            // Original fixed-bow illuminant and its independent 2.4x centre gain.
            float3 green = float3(.035,.36,.055);
            centreLight = green * (family == 7 ? 2.32 : 2.4);
            guide = green * lerp(1.,.16,smoothstep(.22,.78,etch.w));
            rim = float3(.006,.016,.008);
            if (family == 7)
            {
                float tension = saturate(dot(draw,float4(.14,.23,.63,.65))+.30*release);
                guide = lerp(guide,float3(.18,.52,.20),tension);
            }
        }
        else if (family == 6)
        {
            centreLight = float3(1.65,.024,.016);
            guide = float3(.90,.026,.018);
            rim = float3(.014,.004,.004);
        }
        else if (family == 0)
        {
            centreLight = float3(1.30,1.37,1.40);
            guide = lerp(centreLight,float3(.23,.25,.255),smoothstep(.038,.48,etch.w));
        }
        else if (family == 1)
        {
            // VX-16 1-6x24 SFP CQB-BDC: daylight-bright ruby dot/horseshoe/300-400m hold dots over crisp dark-etched BDC & windage posts.
            centreLight = float3(1.68,.018,.010);
            guide = float3(.026,.030,.036);
            rim = float3(.011,.013,.015);
        }
        else if (family == 2)
        {
            // PX-20 2x24 CQB-BDC: blazing illuminated ruby horseshoe/dot/BDC dots over crisp dark-etched stadia.
            centreLight = float3(1.65,.018,.010);
            guide = float3(.028,.032,.038);
            rim = float3(.012,.014,.016);
        }
        else if (family == 3)
        {
            centreLight = float3(.82,1.07,1.17);
            guide = float3(.32,.43,.46);
        }
        else if (family == 8)
        {
            centreLight = float3(.66,1.0,.84);
            guide = float3(.27,.40,.33);
        }
        else if (family == 4 || family == 9)
        {
            // Authentic Soviet PSO-1M2 4x24: glowing warm amber-red chevrons & 1.7m rangefinder over crisp dark-etched mil scale.
            centreLight = float3(1.55,.145,.025);
            guide = float3(.024,.028,.032);
            rim = float3(.010,.012,.014);
        }
        else // DW715
        {
            centreLight = float3(1.02,1.00,.94);
            guide = lerp(centreLight,float3(.27,.26,.24),smoothstep(.04,.34,etch.w));
        }
        return centreLight*etch.z + guide*(etch.x-etch.z) + rim*(etch.y-etch.x);
    }
};
GlassInk glassInk;
