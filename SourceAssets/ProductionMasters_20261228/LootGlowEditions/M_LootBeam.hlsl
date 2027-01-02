float h=saturate(UV.x); float w=abs(UV.y-.5);
 float body=exp(-w*w*90)*.20+exp(-w*w*2000)*.62;
 float ends=smoothstep(0,.018,h)*pow(1-h,1.4);
 return body*ends*(.94+.06*sin(Time*2.4));