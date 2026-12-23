"""Measure the five published source takes against the matching V37 input."""
from author import *
summary={}
for key,(first,last) in fields.items():
    row={}
    for version,folder in [('V37',original),('V38',b)]:
        data=np.load(folder/(key+'.npz'))
        m=dict(zip(names,data['poses'].swapaxes(0,1)))
        hand=q(m,'hand_l')
        A=q(m,'grip_l')@rest
        sign=dot(hand@lf[:,1],A[:,:,1])
        f,t,w=angles(m)
        wrist=length(w)
        rel=tr(hand)@A
        dev=angle(rel@rel[0].T)
        offset_local=mv(tr(hand),loc(m,'grip_l')-loc(m,'hand_l'))
        row[version]=dict(samples=len(sign),reverse_samples=int(np.sum(sign<0.)),
            attack_forward_min=float(min(sign[first:last+1])),wrist_peak_deg=float(max(wrist)),
            forearm_peak_deg=float(max(abs(t))),elbow_min_deg=float(min(f)),
            relative_rotation_deg=float(max(dev)),relative_slide_cm=float(max(length(offset_local-offset_local[0]))),
            lowest_edge_cm=float(min(lower(A,data['axeP']))))
    summary[key]=row
    print(key,'reversed',row['V37']['reverse_samples'],row['V38']['reverse_samples'],'wrist and roll',round(row['V38']['wrist_peak_deg'],2),round(row['V38']['relative_rotation_deg'],5))
(root/'Receipts/hand-fit.json').write_text(json.dumps(summary,indent=2))
