// R30: one immutable 320-card burst. Each UV interval [2*i,2*i+1]
// belongs to a single ion. The same analytic clock runs on both shader stages.
uint ionID=(uint)floor(UV.x*.5);
float2 card=float2(UV.x-2.*float(ionID),UV.y)*2.-1.;
uint groupID=ionID==0u?0u:ionID<12u?1u:ionID<44u?2u:ionID<212u?3u:4u;
float exec=saturate(Execution);
float seconds=max(0.,AgeSec);
float salt=Variant;
float4 dice=frac((float(ionID)+1.)*float4(.754878,.569840,.438576,.819173)+salt*float4(11.73,6.61,9.54,5.79));
dice=frac((dice+dot(dice,dice.wzxy+18.712))*(dice.wxyz+dice.zwxy));
// Masters of each cluster leave first. Stagger smaller daughters so a
// single high-RPM trigger cannot read as a uniformly expanding disc.
float delay=(groupID==1u?.012+.067*dice.y:groupID==2u?.019*dice.y:
             groupID==3u?.006+.090*dice.y*dice.y:.055+.176*dice.y);
float life=(groupID==1u?.24+.24*dice.w:groupID==2u?.24+.22*dice.w:
            groupID==3u?.21+.33*dice.w:.34+.27*dice.w);
float releaseTime=.065*exec;
float flight=max(0.,seconds-releaseTime-delay);
float fraction=saturate(flight/life);
float gather=exec*(1.-smoothstep(.003,.065,seconds));
float pull=gather*(groupID==2u || groupID==3u?1.:0.);
float gate=smoothstep(0.,.009+.013*dice.z,flight)*(1.-smoothstep(.32,1.,fraction));
float envelope=saturate(gate+pull);
