from rig import *
def shell_mesh(d):
    # A small open brass cup with rim, groove, rolled mouth and dark primer.
    length,radius=(3.18,.685) if d else (1.94,.49)
    rings=[(0,.03),(0,.71),(.01,1.),(.1,1.),(.1,.81),(.22,.81),(.26,.98),(length-.025,.965),(length,.945),(length,.87),(length-.05,.85),(.33,.85),(.33,.01)]
    data=[];faces=[]
    k=18
    for t,(z,r) in enumerate(rings):
        for i in range(k):
            a=2*np.pi*i/k;c=np.cos(a);s=np.sin(a)
            n=[c,s,0] if t<9 else [-c,-s,0]
            if t<2:n=[0,0,-1]
            data.append([c*r*radius,s*r*radius,z-length*.5,*n,0,0])
            if t:
                u=(t-1)*k+i;v=(t-1)*k+(i+1)%k
                faces.extend([(u,v,v+k),(u,v+k,u+k)])
    return np.array(data),np.array(faces)
def cases(w,data,props):
    eject=w.id('WPN_SOCKET_Eject')
    cache={}
    for f in props['eject']:
        start=data[f,eject,:3,3].astype('d')
        # The ejection port stays on the same physical side of the gun in both hands.
        seed=np.random.default_rng(int(f)*13+17)
        speed=data[f,w.wp,:3,:3]@np.array([-218.+seed.normal()*12,64.+seed.normal()*14,157.+seed.normal()*18])
        for j in range(21):
            dt=j/60.
            p=start+speed*dt+[0,0,-490.5*dt*dt]
            cache.setdefault(f+j,[]).append(mat(p=p)@rot(85+1842*dt,27+1478*dt,42+494*dt))
    return cache
sprite_v="""#version 430
in vec3 p0;in vec2 attr;in vec3 info;
uniform mat4 vp;uniform mat3 cam;
out vec2 q;out vec3 v;
void main(){
    q=attr;v=info;
    gl_Position=vp*vec4(p0+cam*vec3(attr*info.y,0.),1.);
}"""
sprite_f="""#version 430
in vec2 q;in vec3 v;
out vec4 color;
float random2(vec2 p){return fract(sin(dot(p,vec2(19.127,74.113)))*12615.781);}
float noise(vec2 p){
    vec2 a=floor(p);vec2 q=fract(p);q=q*q*(3.-2.*q);
    return mix(mix(random2(a),random2(a+vec2(1,0)),q.x),mix(random2(a+vec2(0,1)),random2(a+vec2(1,1)),q.x),q.y);
}
void main(){
    float d=length(q);
    if(d>1.)discard;
    float seed=abs(v.z);
    float c=noise(q*4.4+seed)*.67+noise(q*10.6+seed)*.23+noise(q*27.-seed)*.10;
    if(v.z<0.){
        float ang=atan(q.x,q.y)+seed;
        float burst=abs(sin(ang*3.))*.63+abs(cos(ang*5.))*.27;
        float tail=exp(-d*4.9);
        float glow=exp(-d*7.2)*2.7+tail*.4;
        float r=d*(1.48-.39*burst-.82*c);
        float flame=smoothstep(.40,.02,r)*smoothstep(.32,.73,c);
        float peak=smoothstep(.19,.005,r);
        vec3 warm=vec3(3.6,1.28,.14)*flame+vec3(4.,3.35,1.84)*peak+vec3(.53,.115,.024)*glow;
        color=vec4(warm*v.x*(1.-smoothstep(.78,1.,d)),0.);
    }else{
        float a=smoothstep(.16,.73,c)*(1.-smoothstep(.05,1.,d))*v.x;
        color=vec4(vec3(.39,.425,.48)*a,a);
    }
}"""
class Smoke:
    def __init__(self,ctx,gl,write):
        self.gl=gl;self.ctx=ctx;self.write=write
        self.prog=ctx.program(vertex_shader=sprite_v,fragment_shader=sprite_f)
        self.buf=ctx.buffer(reserve=256*6*32)
        self.va=ctx.vertex_array(self.prog,[(self.buf,'3f 2f 3f','p0','attr','info')])
    def draw(self,play,vp,camera,fx,target):
        if not fx:return
        data=[]
        for side,i,f in fx:
            w=play.w[side];b=play.b[side][f];d=i-f
            p=b[w.id('WPN_SOCKET_Muzzle'),:3,3]
            axis=-b[w.wp,:3,1];scale=1.32 if w.key=='D' else .91
            if d<3:
                strength=(1.,.52,.08)[d]
                data.append([*(p+axis*(3.4+d*2.)),strength,8.2*scale,-(1.4+i*.331)])
                data.append([*(p+axis*(8.+1.6*d)),strength*.68,6.1*scale,-(1.7+i*.521)])
            if d>=1:
                for r in range(4):
                    dt=d/60.;u=f*2.44+r*4.21
                    v=p+axis*(1.8+d*(.22+r*.18))+np.array([np.sin(u)*d*.19,0,.31*d+.17*r*d])
                    opacity=.34*np.exp(-dt*6.7)*(1-smooth(18,26,d))
                    data.append([*v,opacity,(1.4+.31*d)*scale,u*.103+.08*dt])
        if not data:return
        tri=np.array([[-1,-1],[-1,1],[1,1],[1,1],[1,-1],[-1,-1]],'f')
        a=np.repeat(np.array(data,'f'),6,0)
        vertices=np.hstack([a[:,:3],np.tile(tri,(len(data),1)),a[:,3:]])
        self.buf.write(vertices.tobytes())
        self.write(self.prog['vp'],vp);self.write(self.prog['cam'],camera[:3,:3])
        target.depth_mask=False
        self.ctx.enable(self.gl.BLEND);self.ctx.blend_func=self.gl.ONE,self.gl.ONE_MINUS_SRC_ALPHA
        self.va.render(vertices=len(vertices))
        self.ctx.disable(self.gl.BLEND);target.depth_mask=True
