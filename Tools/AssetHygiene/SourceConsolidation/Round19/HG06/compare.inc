# Run at the end of the isolated export. Read only the action from the archived reference.
def curves(a):
    return {(fc.data_path,fc.array_index):[(tuple(k.co),k.interpolation) for k in fc.keyframe_points]
            for layer in a.layers for strip in layer.strips for bag in strip.channelbags for fc in bag.fcurves}
rebuilt=curves(bpy.data.actions[P.clip_name])
with bpy.data.libraries.load(sys.argv[-1], link=False) as (src,dst):
    dst.actions=[P.clip_name]
reference=curves(dst.actions[0])
if reference.keys()!=rebuilt.keys() or not reference:
    raise RuntimeError('Action channel set mismatch')
errors=[]
keys=0
for name,points in reference.items():
    current=rebuilt[name]
    if [(k[0][0],k[1]) for k in points]!=[(k[0][0],k[1]) for k in current]:
        raise RuntimeError(str(name))
    keys+=len(points)
    errors.extend(abs(old[0][1]-new[0][1]) for old,new in zip(points,current))
evidence={'action':P.clip_name,'channels':len(reference),'keys':keys,'max_key_delta':max(errors),'different_values':sum(v>0 for v in errors)}
(P.project/'comparison.json').write_text(json.dumps(evidence,indent=2))
if max(errors)>1e-6:
    raise RuntimeError(str(evidence))
