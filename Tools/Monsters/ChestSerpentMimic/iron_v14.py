"""Fixed-step necklace dynamics for the offline preview. Same constraints as SerpentTrail."""
from mathutils import Vector,Quaternion,Matrix
import math,json
def tangent(P,i):
    return (P[min(len(P)-1,i+1)]-P[max(0,i-1)]).normalized()
class Iron:
    def __init__(self,arm,path):
        self.a=arm
        self.meta=json.loads(path.read_text('utf8'))
        self.n=len(self.meta)
        self.bind=[arm.data.bones[m['name']].matrix_local.copy() for m in self.meta]
        self.rest=[b.translation for b in self.bind]
        self.norm=[]
        axis=[arm.data.bones[n].head_local for n in ('neck_02','neck_03','neck_04','neck_05','chest_lower')]
        for i,p in enumerate(self.rest):
            choices=[]
            for l,r in zip(axis,axis[1:]):
                v=r-l
                choices.append(p-l-v*max(0,min(1,(p-l).dot(v)/v.length_squared)))
            radial=min(choices,key=lambda x:x.length)
            t=tangent(self.rest,i)
            self.norm.append((radial-t*radial.dot(t)).normalized())
        self.state=None

    def step(self,offset):
        P=self.a.pose.bones
        tr={name:P[name].matrix@P[name].bone.matrix_local.inverted() for name in ('neck_02','neck_03','neck_04','neck_05','chest_lower')}
        rot={name:mat.to_quaternion() for name,mat in tr.items()}
        goal=[];axis=[];delta=[]
        for i,m in enumerate(self.meta):
            q=Quaternion((0,0,0,0));center=offset.copy()
            for name,w in m['skin'].items():
                r=rot[name].copy()
                if r.dot(rot['neck_04'])<0:r.negate()
                q=q+r*w
                center+=(tr[name]@self.rest[i])*w
            q.normalize()
            goal.append(center);axis.append(q@self.norm[i]);delta.append(q)
        n=self.n
        if self.state is None:
            self.state=([p.copy() for p in goal],[Vector() for p in goal],goal)
        x,v,prev=self.state
        h=1/120
        for sub in (.5,1.):
            targets=[prev[i].lerp(goal[i],sub) for i in range(n)]
            old=[p.copy() for p in x]
            for i in range(n-1):
                free=max(0,1-i/8)
                speed=(goal[i]-prev[i])*60
                v[i]+=((targets[i]-x[i])*(1120-1040*free)+(speed-v[i])*(25-20*free)+Vector((0,0,-980)))*h
                x[i]+=v[i]*h
            x[-1]=targets[-1].copy()
            for j in range(9):
                # Limit changes in adjacent offsets, retaining the bend of the underlying neck.
                for i in range(n-2,-1,-1):
                    diff=(x[i]-targets[i])-(x[i+1]-targets[i+1])
                    limit=1.23+1.02*max(0,1-i/8)
                    if diff.length>limit:
                        x[i]-=diff-diff.normalized()*limit
                for i in range(n-2,-1,-1):
                    d=x[i]-x[i+1]
                    diff=d-d.normalized()*(self.rest[i]-self.rest[i+1]).length
                    fraction=1 if i==n-2 else .57
                    x[i]-=diff*fraction
                    if i<n-2:x[i+1]+=diff*(1-fraction)
                for i in range(n-1):
                    d=x[i]-targets[i]
                    d+=axis[i]*max(0,-.44-d.dot(axis[i]))
                    limit=1.4+14.5*max(0,1-i/8)**1.5
                    x[i]=targets[i]+(d.normalized()*limit if d.length>limit else d)
            for i in range(n):
                v[i]=(x[i]-old[i])/h
                if v[i].length>1750:v[i].length=1750
        self.state=x,v,goal
        for i,m in enumerate(self.meta):
            q=(delta[i]@tangent(self.rest,i)).rotation_difference(tangent(x,i))@delta[i]
            world=(q@self.bind[i].to_quaternion()).to_matrix().to_4x4()
            world.translation=x[i]-offset
            pb=P[m['name']]
            pb.matrix_basis=self.bind[i].inverted()@tr[pb.parent.name].inverted()@world
