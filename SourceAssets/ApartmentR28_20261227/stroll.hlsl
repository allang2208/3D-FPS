// Each vertex carries a shared offset and a signed limb coefficient, in station metres.
// Paths on the bank are straight chords no longer than 78 m, parallel lanes for the two directions.
float2 dir = V.xy;
float span=max(length(dir),1.);
float person=floor(K.y);
float gait=(frac(K.y)-.5)*2.51;
float speed=1.03+.47*frac(person*.693471);
float t=frac(K.x+T*speed/span);
float walk=(T*speed/.754+person*.321)*3.141593;
float along=.31*sin(walk)*gait;
float bob=2.2*(1.-cos(walk*2.));
float lift=max(0.,cos(walk)*gait)*12.;
float hidden=1.-smoothstep(.003,.021,min(t,1.-t));
return float3((dir*(t-K.x)+dir/span*along)*100.,lift+bob-289.*hidden);
