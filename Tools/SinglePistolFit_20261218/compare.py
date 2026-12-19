"""Reconstruct UE grip-space and legacy local-space blends from saved compressed poses.
Composites show geometry and restored contact curves, without game lighting or camera shake."""
from sprint import *
def mixq(a,b,u):
    x=Rotation.from_matrix(a).as_quat();y=Rotation.from_matrix(b).as_quat()
    return Rotation.from_quat((1-u)*x+u*np.sign(np.dot(x,y))*y).as_matrix()
def grip(d,p):
    return np.linalg.inv(p[d.id('hand_'+d.dominant)])@p[d.id('WPN_root')]
def solve(d,x,y,u):
    start=matrix(x['b']);end=matrix(y['b']);mix=blend(d,x,y,u)
    a=grip(d,start);z=grip(d,end)
    target=(1-u)*a+u*z;target[:3,:3]=mixq(a[:3,:3],z[:3,:3],u)
    corrected=mix.copy();root=d.id('WPN_root')
    delta=mix[d.id('hand_'+d.dominant)]@target@np.linalg.inv(mix[root])
    for i,k in enumerate(d.names):
        j=i
        while j!=-1 and j!=root:j=d.parents[j]
        if j==root:corrected[i]=delta@mix[i]
    # Match the animation node's support constraint only when the endpoints
    # have the same secondary contact. Rotate the two arm segments to the new wrist.
    side='r' if d.dominant=='l' else 'l'
    hand=d.id('hand_'+side);elbow=d.parents[hand];upper=d.parents[elbow]
    sa=np.linalg.inv(start[root])@start[hand];sb=np.linalg.inv(end[root])@end[hand]
    if np.linalg.norm(sa[:3,3]-sb[:3,3])<.0022 and Rotation.from_matrix(sa[:3,:3].T@sb[:3,:3]).magnitude()<.025:
        frame=sa*(1-u)+sb*u;frame[:3,:3]=mixq(sa[:3,:3],sb[:3,:3],u)
        goal=corrected[root]@frame
        a,e,w=mix[[upper,elbow,hand],:3,3];g=goal[:3,3];length=np.linalg.norm(g-a);axis=(g-a)/length
        norm=lambda v:v/np.maximum(np.linalg.norm(v),1e-8)
        side=norm((e-a)-axis*((e-a)@axis));lu=np.linalg.norm(e-a);ll=np.linalg.norm(w-e)
        along=(lu**2-ll**2+length**2)/(2*length);e2=a+along*axis+side*np.sqrt(max(0,lu**2-along**2))
        new={}
        for joint,old,updated,startp in [(upper,e-a,e2-a,a),(elbow,w-e,g-e2,e2)]:
            rot=Rotation.align_vectors(updated,old)[0].as_matrix()
            new[joint]=mix[joint].copy();new[joint][:3,:3]=rot@mix[joint][:3,:3];new[joint][:3,3]=startp
        new[hand]=goal
        for i,p in enumerate(d.parents):
            if i in new:corrected[i]=new[i]
            elif p in new:
                new[i]=corrected[p]@np.linalg.inv(mix[p])@mix[i];corrected[i]=new[i]
    def drift(p):
        return float(np.linalg.norm((grip(d,p)-target)[:3,3])*1000.)
    return mix,corrected,drift(mix),drift(corrected)
def correction(d):
    raw=(np.load(job/'mirrored.npz')['deltas'] if d.dominant=='l' else np.load(src/'Basis.npz')['shapes'])
    if d.key=='VL':raw=np.concatenate((raw,(other-co)[None]))
    basis=(other if d.key=='NL' else co)*[1,-1,1]
    dist,i=cKDTree(basis).query(d.v[d.arm])
    if dist.max()>.002:raise ValueError((d.key,dist.max()))
    return raw[:,i]*[1,-1,1]
def run():
    from PIL import Image,ImageDraw,ImageFont
    report={};canvas=Image.new('RGB',(1240,838),'#101920');pen=ImageDraw.Draw(canvas)
    font=lambda n:ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',n)
    for k,x in [('M1911',0),('PIT VIPER',620)]:
        pen.text((x+22,18),k+'   /   单持冲刺',font=font(24),fill='#eff5fd')
        for j,t in enumerate(['修正前','修正后']):
            pen.text((x+22+295*j,64),t,font=font(18),fill=('#ebac70' if j==0 else '#6ce2ce'))
    for k in ('N','V','NL','VL'):
        d=Model(k,'Revised');d.parents=json.load(open(job/'Revised'/(k+'.json')))['parents']
        rows={}
        for role in ['sprint','sprint_empty']:
            gaps=[]
            for idle,spr in zip(d.clips[role.replace('sprint','idle')],d.clips[role]):
                for u in np.linspace(0,1,41):
                    before,after,err0,err1=solve(d,idle,spr,u)
                    gaps.append((err0,err1))
            rows[role]=dict(max_mm=np.max(gaps,0).tolist(),samples=len(gaps),curve_peak=np.max(abs(np.array([x['c'] for x in d.clips[role]])),axis=0).tolist())
        print(k,rows['sprint']['max_mm'],rows['sprint']['curve_peak'][:3],rows['sprint']['curve_peak'][-1],flush=True)
        report[k]=rows
        if k.endswith('L'):continue
        old=Model(k);old.parents=json.load(open(job/'Baseline'/(k+'.json')))['parents']
        approx=correction(d)
        for j,u in enumerate([.25,.5,1.]):
            x0=20 if k=='N' else 640;y=100+j*228
            for col,model in enumerate([old,d]):
                a=model.clips['idle'][0];b=model.clips['sprint'][2]
                bm=solve(model,a,b,u)[col]
                offsets=np.zeros_like(model.v)
                if col==1 or k=='N':
                    q0=d.clips['idle'][0];q1=d.clips['sprint'][2]
                    w=(1-u)*np.array(q0['c'])+u*np.array(q1['c'])
                    offsets[model.arm]=(w@approx.reshape(len(w),-1)).reshape(-1,3)
                v=skin(model,bm,offsets)
                pic=Image.fromarray(fp(model,v,bm)[52:272,85:375])
                canvas.paste(pic,(x0+col*295,y))
                pen.text((x0+col*295+6,y+4),str(round(u*100))+'%',font=font(15),fill='#c8dcde')
    pen.text((20,795),'UE 压缩姿态采样   /   25%、50%、100% 为冲刺混合权重   /   几何示意，非实机截图',font=font(18),fill='#b7cdd6')
    canvas.save(job/'SprintFit.png')
    (job/'comparison.json').write_text(json.dumps(report,indent=2))
if __name__=='__main__':run()
