float2 p=UV-.5;float r=length(p);
 float halo=exp(-r*r*34)*.23;float core=exp(-r*r*420)*.65;
 float spark=exp(-abs(p.x)*150-abs(p.y)*20)*.15+exp(-abs(p.y)*150-abs(p.x)*20)*.15;
 return saturate((halo+core+spark)*smoothstep(.5,.37,r))*(.95+.05*sin(Time*2.4));