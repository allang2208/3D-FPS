from shape import *
rows=np.load(V/'keys.npy')
def fv(v):
 return '{'+','.join('%.5f'%a for a in v)+'}'
s=['// ROSELINE V7. Per-frame wrist translation, wrist rotation and 19 local digit rotations.']
for i,x in enumerate(rows[:195]):s.append('        { %d., %s, %s, { %s } },'%(i,fv(x[0]),fv(x[1]),', '.join(fv(a) for a in x[2:])))
(V/'ASH12RoseLineReturn.inl').write_text('\n'.join(s)+'\n')
