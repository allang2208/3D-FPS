from nest import *
import shutil
old=W.with_name(W.name[:-1]+'2')
for key in ['A_Armor','B_Corona','D_Frame','C_Trim']:
 d=np.load(W/(key+'.npz'));ref=np.load(old/(key+'.npz'))
 bad=[]
 for j,n in enumerate(d['names']):
  v,t,u=[d[str(j)+k] for k in ('xyz','tri','uv')]; a=area(v[t]);b=area(u[t].astype(float))
  suspect=np.where((a<=1.e-9)|(b<=0))[0]
  if len(suspect):
   print('face check',n,len(suspect),v[t[suspect[0]]])
  if n not in ref['names']:bad.append(n);continue
  ix=str(ref['names'].tolist().index(n))
  for k in ('xyz','tri','mid','ids'):
   if not np.array_equal(d[str(j)+k],ref[ix+k]):bad.append(n+' '+k)
 print(key, 'changed',bad)
 if bad or not np.array_equal(d['names'],ref['names']):continue
 for suffix in ['_UV.npz','_packing.json','_split.json']:
  if (old/(key+suffix)).exists():shutil.copyfile(old/(key+suffix),W/(key+suffix))
 print('transferred',key)
