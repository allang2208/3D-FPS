"""Extract skinned contact paths from the actual artwork in centimetres."""
import bpy, numpy as np, math, os, json, sys
from pathlib import Path
from mathutils import Vector
scene=bpy.context.scene
rig=next(o for o in scene.objects if o.type=='ARMATURE')
mesh=next(o for o in scene.objects if o.type=='MESH' and o.name=='SK_AbyssalChoirMatriarch')
out=Path(os.environ['CHOIR_BATCH'])
work=Path(os.environ['CHOIR_WORK'])
def geometry(m):
    a=np.empty(len(m.data.vertices)*3,'f')
    m.data.vertices.foreach_get('co',a)
    p=a.reshape(-1,3)
    return np.c_[p[:,0],-p[:,1],p[:,2]]
def probes():
    p=geometry(mesh)
    x,y,z=p.T
    def patch(mask,direction):
        ids=np.flatnonzero(mask)
        return ids[np.argsort(direction[ids])[-min(32,len(ids)):]]
    return {
        'fang':patch((abs(x)<36)&(z>218)&(z<345),y),
        'chin':patch((abs(x)<31)&(y>174)&(z>202)&(z<285),-z),
        'nose':patch((abs(x)<34)&(z>310)&(z<362),y),
        'talon':patch((x>120)&(z<59),y),
        'otherTalon':patch((x<-120)&(z<59),y),
        'wrist':patch((x>136)&(y>142)&(z<30),-z),
        'right':patch((x<-136)&(y>142)&(z<30),-z),
        'hindL':patch((x>36)&(y<-100)&(z<30),-z),
        'hindR':patch((x<-36)&(y<-100)&(z<30),-z)
    }

def trace(tag,clips):
    tracked=probes()
    print('CHOIR landmarks', {k:len(a) for k,a in tracked.items()},flush=True)
    result={}
    for key,(action,contact) in clips.items():
        rig.animation_data.action=bpy.data.actions[action]
        n=int(rig.animation_data.action.frame_range[1])
        scene.frame_end=n
        scene.frame_start=0
        values={k:[] for k in tracked}
        joints=['Head','Jaw','Shoulder_L','Elbow_L','Shoulder_R','Elbow_R','Wrist_L','Wrist_R','Chest','Pelvis']
        for k in joints:values[k]=[]
        for i in range(n+1):
            scene.frame_set(i)
            geo=geometry(mesh.evaluated_get(bpy.context.evaluated_depsgraph_get()))
            for k,ix in tracked.items():values[k].append(geo[ix].mean(axis=0).tolist())
            for k in joints:
                v=rig.pose.bones[k].head
                values[k].append([v.x,-v.y,v.z])
        result[key]=dict(contact=contact,frames=n,points=values)
        pt={'Bite':'fang','RakeRight':'otherTalon'}.get(key,'talon')
        brace='wrist' if key=='RakeRight' else 'right'
        a=np.array(values[pt])
        speed=np.linalg.norm(np.diff(a,axis=0),axis=1)*.6
        print(tag,key,'contact',contact,'peak m/s',round(speed[:contact+2].max(),2),'at',speed[:contact+2].argmax()+1,'contact m/s',round(speed[contact-1],2),'stance foot max movement cm', {k:round(float(np.linalg.norm(np.array(values[k])-values[k][0],axis=1).max()),2) for k in ('wrist','right','hindL','hindR')},flush=True)
        for i in [0,contact-17,contact-10,contact-5,contact-2,contact,contact+3,contact+8]:
            print('%02d'%i,pt,np.round(a[i],1).tolist(), 'support',np.round(values[brace][i],1).tolist(),flush=True)
    (out/(tag+'.json')).write_text(json.dumps(result),encoding='utf8')

if __name__=='__main__':
    trace('baseline',{'Bite':('A_Choir_Bite',44),'Rake':('A_Choir_Rake',57)})
