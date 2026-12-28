from paths import *
cases=[('factory',None,None)]
for i,k in enumerate(['RD01','HX10','EOTH','PX20','KV','VX16','TX800']):
    cases.append((k,NAMES[k],NAMES[['BL01','FL01','RL01'][i%3]]))
cases.extend([('lower',None,'flashlight'),('upper','panoramic_red_dot',None)])
lines=[]
for key,top,lower in cases:
    out=(REVIEW/(key+'.png')).as_posix()
    opts=','.join(f'{a}={b}' for a,b in [('optic',top),('tactical',lower)] if b)
    lines.append(f'ue_725|{out}|{opts}')
(WORK/'batch.txt').write_text('\n'.join(lines)+'\n',encoding='utf8')
