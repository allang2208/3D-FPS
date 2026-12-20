"""Shared 4K metal/roughness output, BL-01 palette from the selected high source. Only optical IDs emit."""
from pathlib import Path
rl=Path(__file__).resolve().parents[2]/'RedLaser_20261219'
base=(rl/'finish.py').read_text(encoding='utf8')
base=base.replace('T_RL01_','T_BL01_').replace('M[3864:]=17','M[3864:]=18')
a=base.index('palette=');b=base.index('rng=')
base=base[:a]+'''palette=np.array([
[0,0,0,0,.5,0],
[.032,.036,.043,1,.425,.010],[.056,.061,.066,1,.37,.008],[.112,.12,.134,1,.32,.006],
[.013,.016,.021,1,.33,.006],[.004,.006,.0105,0,.33,.0025],[.005,.006,.0075,0,.59,.014],
[.014,.016,.019,0,.63,.019],[.34,.166,.047,1,.365,.005],[.72,.45,.187,1,.285,.004],
[.94,.715,.39,1,.211,.002],[.49,.42,.299,0,.48,.005],[.002,.0025,.003,0,.82,.002],
[.46,.133,.008,1,.106,.0003],[.08,.019,.001,1,.165,.001],[.95,.28,.01,0,.17,.0001],
[.93,.5,.04,0,.17,.0001],[.245,.24,.213,1,.41,.003],[.023,.025,.029,1,.425,.009]
],dtype='f')
'''+base[b:]
base=base.replace('turned=np.isin(M,[3,4,9])','turned=np.isin(M,[3,4,8,9])&((S[:,:,0]<-33)|(S[:,:,0]>35)|(S[:,:,2]>17))')
base=base.replace('np.abs(x-.995)-19.575','x+12.97').replace('marker=np.isin(M,[8,10,11])','marker=np.isin(M,[11,17])')
base=base.replace('shell=np.isin(M,[1,2,12])&(S[:,:,11]<54)','shell=np.isin(M,[1,2])&(z>-16.5)')
a=base.index('r=np.hypot(x[glass]');b=base.index('rgb*=',a)
base=base[:a]+'''r=np.hypot(x[glass]+38.63,dist[glass])*.20
for k,values in enumerate([[1,1,.94,.39,.125,.815,.22,.063,.57],[.76,.50,.25,.073,.026,.42,.083,.008,.16],[.06,.009,.001,.002,.0006,.013,.001,.001,.001]]):
    rgb[:,:,k][glass]=np.interp(r,[0,.16,.39,.55,.665,.696,.725,.874,.96],values)
'''+base[b:]
base=base.replace('(.38/14.)','(.74/22.)').replace('[1,.002,.005])*3.8/14.','[1,.295,.005])*8./22.').replace('[1,.105,.04]','[1,.68,.143]')
# Normalize the sub-texel tangent projections on hard breaks so the narrow gold
# strips retain a continuous specular response as the viewing angle changes.
base=base.replace("normal[3864:]=[0.,0.,1.]","""normal[3864:]=[0.,0.,1.]
import json
ids=json.loads((tmp/'low.json').read_text(encoding='utf8'))
weights=np.array([.09 if tag[0].startswith(('Gilt flash','Front chamfer plate','Lower gilt','Aft inlay','Gilded ray','Cardinal ray','Long needle')) else .34 if tag[0].startswith(('Stepped captive','Shoe • thrust','Zero wheel • key','Zero wheel • satin','Bridge • gold')) else 1.0 for tag in ids],dtype='f')
strength=weights[S[:,:,11].astype('i')][ij]
normal[:,:,:2]*=strength[:,:,None]
normal[:,:,2]=1.-strength*(1.-normal[:,:,2])
del strength
""")
base=base.replace('micro=(lobes*.37+tool*.22)*palette[M,5]', 'micro=(lobes*.33+tool*.18)*palette[M,5]')
exec(compile(base,str(rl/'finish.py'),'exec'))
