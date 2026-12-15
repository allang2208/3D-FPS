// Keep the original cut-sapphire colour, clear coat, sculpted normal and
// fracture lookups. This extra transmitted light is specific to fast shards.
// Do not multiply the body pedestal by dust, ambient occlusion or rim masks.
float choirFace = saturate(0.5 + 0.5*dot(N_fine,float3(0.36,-0.48,0.8)));
float choirCut = saturate(0.55*facetSub + 0.45*choirFace);
float choirEdge = pow(1.0-saturate(abs(dot(N_fine,V))),2.6);
float choirVein = saturate(veinMid*0.63 + curv*0.46 + stepFrost*0.32 + sparkleIn*0.49);
float3 choirBlue = lerp(float3(0.007,0.090,0.50),float3(0.016,0.285,1.12),choirCut);
float3 choirIce = float3(0.11,0.64,1.25)*choirEdge + float3(0.10,0.52,0.86)*choirVein;
float3 choirFlash = float3(0.28,0.63,0.95)*pow(choirFace,12.0);
OutEmissive = choirBlue + choirIce + choirFlash + saturate(outEmissive)*0.28;
