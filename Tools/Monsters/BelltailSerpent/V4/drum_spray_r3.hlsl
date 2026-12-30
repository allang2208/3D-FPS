// Only lift the inner spray. Keep the radius and height of the contact crest stable.
float a=Ridge.y*6.2831853;
float t=Pulse.x;
float x=Ridge.x;
float lobes=pow(saturate(.50+.50*cos(16.*a+Style.w*1.2566)),3.);
float shards=saturate(.5+.5*sin(31.*a-9.*t)+.25*sin(7.*a+7.*t));
float plume=step(2.5,Style.y);
float moving=1.-step(.5,Style.y);
float mask=smoothstep(.03,.22,x)*(1.-smoothstep(.54,.74,x));
float rise=plume*(17.+49.*lobes)+moving*(9.+29.*lobes)*smoothstep(.0,.16,Style.z);
float up=shards*mask*rise*saturate(Pulse.y);
return float3(0.,0.,up);
