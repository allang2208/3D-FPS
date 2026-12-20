"""Reduce the three read-only UE captures and triangle results into the R2 receipt."""
from evaluate import *
def report():
    metrics={v+'_'+k:r for v in variants for k,r in json.loads((W/(v+'_metrics.json')).read_text()).items()}
    hold=json.loads((W/'Contact/intersections.json').read_text())
    move=json.loads((W/'Moving/moving.json').read_text())
    curve=json.loads((W/'Unwrap/moving.json').read_text())
    assert set(metrics)==set(hold)==set(move)==set(curve)
    body={}
    n=0
    for v in variants:
        names,starts,data=load(v)
        body[v]=dict(samples_per_configuration=len(names),clips=sum('+' not in k for k in starts),blends=sum('+' in k for k in starts))
        n+=len(names)*6
    def rim(key,kind):
        return round(-min(0.,max(r[key][kind][1] for r in metrics.values()))*10.,3)
    def stats(k):
        return {kind:rim(k,kind) for kind in ['skin','sleeve','chain']}
    links=['L1','L2']
    results=dict(version='ASH12 Support R2',rate_hz=120,body=body,configurations=len(metrics),total_per_view=n,
        scope='UE commandlet sampling, synthetic 0.3s transitions, isolated skin and attachment geometry. No PIE or network test.',
        rim_below_lower_frustum_mm=dict(nominal=stats('new'),wide=stats('wide')),
        arm_length_cm={key:[min(r['new'][key][0] for r in metrics.values()),max(r['new'][key][1] for r in metrics.values())] for key in links},
        max_steady_bend_deg={k:max(r[k]['steady_wrist'] for r in metrics.values()) for k in ('old','new')},
        max_wrist_bend_deg={k:max(r[k]['wrist'][1] for r in metrics.values()) for k in ('old','new','wide')},
        wrist_twist_relative_to_last_helper_deg={k:max(r[k]['axial_wrist'][1] for r in metrics.values()) for k in ('old','new','wide')},
        max_held_drift_mm=max(r['plant_mm'] for r in metrics.values()),
        held_triangles={kind:sum(x[kind]['count'] for x in hold.values()) for kind in ['skin','gloves']},
        moving_samples={kind:sum(x[kind]['samples'] for x in move.values()) for kind in ['skin','gloves']},
        moving_hit_samples={kind:sum(len(x[kind]['hits']) for x in move.values()) for kind in ['skin','gloves']},
        unwrapping_samples={kind:sum(x[kind]['samples'] for x in curve.values()) for kind in ['skin','gloves']},
        unwrapping_hit_samples={kind:sum(len(x[kind]['hits']) for x in curve.values()) for kind in ['skin','gloves']},
        exclusions='No frame inter-sample guarantee. Independent bare-hand and glove surface vs fore-end and mounted grip only. Other garments, full gameplay overlays and arbitrary loadout changes are not simulated.')
    (W/'summary.json').write_text(json.dumps(results,indent=2),'utf8')
    print(json.dumps(results,indent=1))
if __name__=='__main__':report()
