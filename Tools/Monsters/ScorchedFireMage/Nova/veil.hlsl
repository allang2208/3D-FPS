// Polar UVs are continuous across the crown, even when the camera is inside.
float2 p=(UV-.5)/.487;
float r=saturate(length(p)), theta=r*1.57079633;
float2 az=p/max(r,.0001);
float3 radial=float3(az*sin(theta),cos(theta));
float3 view=normalize(Sight);
float v=dot(view,radial);
// Distance from the camera ray to a short vertical segment through the caster.
// Feather the glass there instead of cutting a hole or using a screen-space mask.
float3 lower=float3(0,0,.285)-radial;
float3 intercept=lower-view*dot(lower,view);
float3 spine=float3(0,0,1)-view*view.z;
float nearest=clamp(-dot(intercept,spine)/max(.001,dot(spine,spine)),0,.42);
float aperture=smoothstep(.048,.46,length(intercept+nearest*spine));
float window=lerp(.14,1.,aperture);
float grazing=1-saturate(abs(v));
float fres=grazing*grazing;
float h=radial.z;
float t=saturate(Charge), b=max(Burst,0);
float clock=t*5+b;
float heat=smoothstep(.72,1,t);
float pulse=pow(.5+.5*cos(12*clock+8*t*t),4)*heat;
float side=lerp(.28,1,smoothstep(-.12,.04,v));
float clearCenter=smoothstep(.10,.62,grazing);
float angle=atan2(p.y,p.x);
float4 plate=Texture2DSample(Field,FieldSampler,UV);
float2 wind=float2(.058,-.041)*clock;
float curl=Texture2DSample(Field,FieldSampler,p*.83+wind).a-.5;
float plume=Texture2DSample(Field,FieldSampler,p*1.72+curl*.21-wind*1.4).a;
float floss=Texture2DSample(Field,FieldSampler,p*3.1+curl*.32+wind*2.1).a;
float swell=curl*.19 + (plume-.5)*.062;
float flow=saturate(.24+plume*.69+curl);
float thin=exp2(-abs(floss-.46+curl*.15)*32);
float u=smoothstep(.02,.78,t);
float margin=.97+(.09-.97)*u;
float front=r-margin+swell*.40;
float rise=smoothstep(-.065,.016,front)*smoothstep(.018,.10,t);
float cap=smoothstep(.66,.8,t);
rise=lerp(rise,1,cap);
float lip=(exp2(-abs(front)*270)*1.6+exp2(-abs(front)*53)*.58)
         *(1-cap)*smoothstep(.018,.12,t);
float shock=exp2(-abs((1-r)+swell*.3-frac(t*2.48)*1.36)*55)*smoothstep(.16,.54,t);
float corona=exp2(-abs(r-.968+swell*.1)*66);
float vein=pow(saturate(plate.r*1.28),1.4);
float fac=plate.g;
float sparkle=plate.b*pow(.5+.5*cos(clock*7.2+fac*28+curl*8),5);
float rail=pow(saturate(.5+.5*sin(h*28+angle*3+curl*3-clock*5)),7);
float light=pow(saturate(.55+.45*cos(fac*12+clock*2.3+h*4)),5);
float live=(.038+light*.55+clearCenter*.35+heat*.18+shock*.7);
float fracture=vein*live*rise;
float etch=(.15+clearCenter*.75)*smoothstep(.22,.54,t);
float arcing=(thin*rail+flow*.08)*etch;
// At contact, fracture faces start popping from the base, not after a flash hold.
float breakAge=saturate(b/.185);
float alive=1-smoothstep(.044,.185,b);
float torn=1-smoothstep(.815,.952,breakAge+.82*fac+.35*curl+.19*r);
float fade=lerp(1,torn,step(0,Burst))*alive;
float excite=.78+.35*heat+.28*pulse+2.3*exp2(-b*27)*step(0,Burst);

// Engraved, slowly turning lower band. Keep the sightline to the hands clear.
float a=angle-clock*.18;
float bandR=.739+(r-.87)*1.47;
float2 glyphUV=.5+.5*float2(cos(a),sin(a))*bandR;
float4 engraving=Texture2DSample(Arc,ArcSampler,glyphUV);
float glyph=engraving.g*smoothstep(.790,.824,r)*(1-smoothstep(.92,.95,r));
float glint=pow(saturate(.5+.5*cos(angle*8-clock*4+r*15)),8);
float rim=fres*(.28+flow*.69+thin*.46)+pow(grazing,8)*.86;
float glass=(.026+fac*.055+flow*.052+rail*.04+clearCenter*.19);
float lock=exp2(-r*r*90)*smoothstep(.68,.80,t)*(.8+pulse);
float3 ink=float3(.008,.028,.27);
float3 arcBlue=float3(.013,.125,.97);
float3 ice=float3(.034,.48,1.36);
float3 white=float3(.36,.95,1.49);
float3 L=ink*(glass*1.65+arcing*.72)+arcBlue*(glass*.53+rim*.83+arcing*.92);
L+=ice*(rim*.38 + corona*(.29+flow*.68)+shock*(.19+flow*.26));
L+=lerp(arcBlue,ice,fac)*(fracture*1.4+glyph*(.48+glint));
L+=white*(sparkle*2.3+pow(vein,3)*(.058+.42*heat)*live+pow(grazing,11)*.56+lock*.65);
// Thread-thin ribbons of light slip across the fractures on separate orbits.
float drift=sin(angle*2-clock*1.52+curl*.55);
float lane=h-.51-drift*.27-.042*cos(angle*5+clock*2.1)-swell*.29;
float split=abs(lane-.038*plume);
float satin=exp2(-abs(lane)*145)+.41*exp2(-split*215)+.22*exp2(-abs(lane)*21);
L+=satin*lerp(float3(.12,.09,.92),ice,flow)*(.21+glint*2.0+light*.5);
L+=float3(.072,.027,.40)*flow*rail*clearCenter*1.35;
L=((L*rise+lip*lerp(arcBlue,ice,flow)*(.42+flow))*side)*excite;
float alpha=saturate((.055+fres*.31+glass*.27+fac*.029+fracture*.16)*rise+lip*.18)*side;
float camera=smoothstep(10,75,DepthCM);
float opacity=clamp(alpha+max(L.b,L.g)*.095,0,.63)*camera*fade*window;
return float4(min(L/max(.09,alpha+L.b*.08),18)*clamp(Inv.x,.46,1.75),opacity);
