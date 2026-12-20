from hand import *
rows={}
h=Skin(2,True)
for fam in families:
 rows[fam]={}
 for rec in read(O/'additional.json')[fam]['clips']:
  k=rec['key']
  a=source(k,'R2/'+fam);p,r,_,lr=chain(a)
  v=h.skin(p,r)
  distances=field('fore')(v).min(1)
  if fam!='base':distances=np.minimum(distances,field(fam)(v).min(1))
  turn=max(float(np.max(R.from_matrix(inv(lr[n][:-1])@lr[n][1:]).magnitude())*57.29578) for n in ('upperarm_l','lowerarm_l','hand_l'))
  rows[fam][k]=dict(mm=round(float(-distances.min())*10,3),index=int(distances.argmin()),peak_degrees=round(turn,2))
  if distances.min()<-.05:print(fam,k,rows[fam][k],flush=True)
 (O/'detail.json').write_text(json.dumps(rows,indent=1),'utf8')
 print(fam,len(rows[fam]),flush=True)
