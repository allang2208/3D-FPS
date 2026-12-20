"""715 review stage using the project GMod offline shader and evaluated R1 data."""
from paths715 import *
import numpy as np,sys,json
from numba import njit
from PIL import Image
sys.path.insert(0,str(project/'Work/DE50XReview_R51_20261217/py'))
import moderngl as gl
D=job/'Film'
meta=json.loads((D/'scene.json').read_text())
def unit(x):return x/np.linalg.norm(x)
inv=np.linalg.inv
root=meta['names'].index('WPN_root')
cams=meta['lens']
ctx = gl.create_standalone_context(require=430)
ctx.enable(gl.DEPTH_TEST)

def load_tex(path):
    img = Image.open(path).convert('RGB')
    if img.width > 2048:
        img = img.resize((2048, 2048), Image.Resampling.LANCZOS)
    a = np.asarray(img)[::-1].copy()
    tex = ctx.texture(img.size, 3, a)
    tex.build_mipmaps()
    tex.filter = gl.LINEAR_MIPMAP_LINEAR, gl.LINEAR
    tex.anisotropy = 4
    return tex


textures={}
for a in meta['mats']:
    prefix=detail/f'T_DW715_Detail_{a}' if a in ('Frame','Cylinder','Steel') else project/'SourceAssets/DanWesson715Upgrade20260914/Textures'/f'T_DW715_Hero_{a}'
    textures[a]=[load_tex(str(prefix)+'_'+s+'.png') for s in ('BaseColor','NormalGL','ORM')]
for i in (1,2):textures[i]=[load_tex(D/f'T_Manny_{i:02d}_{s}.TGA') for s in ('D','N','MSR_MSK')]
F_v9=dict(np.load(D/'hands.npz'));faces=F_v9['vi'][F_v9['tri']]
vs = """#version 430
in vec3 pos; in vec3 no; in vec2 uv;
uniform mat4 vp; uniform mat4 m; uniform mat4 sun;
out vec3 P; out vec3 N; out vec3 Lpos; out vec2 st;
void main(){
    vec4 p = m * vec4(pos, 1.); P = p.xyz; gl_Position = vp * p;
    N = mat3(m) * no; Lpos = (sun * p).xyz * .5 + .5; st = uv;
}"""

fs = """#version 430
in vec3 P; in vec3 N; in vec3 Lpos; in vec2 st;
layout(binding=0) uniform sampler2D albedo;
layout(binding=1) uniform sampler2D nm;
layout(binding=2) uniform sampler2D masks;
layout(binding=3) uniform sampler2DShadow shadow;
layout(binding=5) uniform sampler2D index_detail;
uniform int kind;
uniform int use_index_detail;
uniform vec3 eye;
out vec4 rgb;
float sat(float a){ return clamp(a, 0., 1.); }
float lobe(vec3 a, vec3 b, float h){ return pow(sat(dot(a, normalize(b))), h); }
vec3 skinLight(vec3 n, vec3 l, vec3 v, vec3 light, vec3 c, float r, vec3 f, float wrap){
    vec3 H = normalize(v + l); float nv = sat(dot(n, v)); float nl = sat(dot(n, l)); float nh = sat(dot(n, H));
    float a = max(.05, r * r); float den = nh * nh * (a * a - 1.) + 1.;
    float D = a * a / (den * den); float K = (r + 1.) * (r + 1.) * .125;
    float gg = D / (4. * mix(nv, 1., K) * mix(nl, 1., K));
    vec3 F = mix(f, vec3(1.), pow(1. - sat(dot(v, H)), 5.));
    return light * (c * sat((dot(n, l) + wrap) / (1. + wrap)) + F * gg * nl);
}
void main(){
    bool hand = kind == 2;
    vec3 n = normalize(N);
    vec3 view = normalize(eye - P);
    vec3 base = pow(texture(albedo, st).rgb, vec3(2.2));
    vec3 arm = texture(masks, st).rgb;
    vec3 m = texture(nm, st).xyz * 2. - 1.;
    vec3 dx = dFdx(P), dy = dFdy(P);
    vec2 dt = dFdx(st), du = dFdy(st);
    vec3 tx = cross(dy, n), ty = cross(n, dx);
    vec3 T = tx * dt.x + ty * du.x, B = tx * dt.y + ty * du.y;
    float norm_inv = inversesqrt(max(max(dot(T, T), dot(B, B)), 1.e-12));
    float rough = clamp(arm.g, .24, .94); float metal = arm.b; float ao = mix(1., arm.r, .84);
    if(hand){
        base = mix(vec3(dot(base, vec3(.299, .587, .114))), base, 1.095) * vec3(.57, .525, .501);
        rough = clamp(rough, .46, .76); metal = 0.; ao = 1.;
    }
    if(kind==1){
        m.y*=-1.; rough=clamp(arm.b,.31,.79); metal=arm.r; ao=1.;
        base *= vec3(.60,.63,.67);
    }
    vec3 flatN = n;
    n = normalize(n * max(m.z, .3) + (T * m.x + B * m.y) * norm_inv * (hand ? 1.26 : 1.));
    if(hand && use_index_detail == 1){
        vec3 fold = texture(index_detail, st).rgb;
        float h = fold.r * .025;
        vec3 tang = cross(dy, n);
        vec3 binormal = cross(n, dx);
        float det = dot(tang, dx);
        vec3 grad = sign(det) * (dFdx(h) * tang + dFdy(h) * binormal);
        n = normalize(n - grad / max(abs(det), .000001));
        base *= mix(vec3(1.), vec3(1.027, .939, .916), fold.b);
        base *= mix(vec3(1.), vec3(.83, .78, .75), fold.g);
        rough = clamp(rough + fold.g * .04, .46, .85);
    }
    vec3 l = normalize(vec3(-.65, -.65, 1.));
    vec3 sc = Lpos; sc.z -= .00045 + .00118 * (1. - sat(dot(flatN, l)));
    float sh = 0.;
    for(int i = 0; i < 12; i++){
        float a = 2.39996 * i; float k = (.72 + float(i) * .27) / 2048.;
        sh += texture(shadow, vec3(sc.xy + vec2(cos(a), sin(a)) * k, sc.z));
    }
    sh /= 12.;
    vec2 edge = min(sc.xy, vec2(1.) - sc.xy);
    sh = mix(1., sh, smoothstep(.0, .058, min(edge.x, edge.y)));
    vec3 c = base * (1. - metal * .93); vec3 f = mix(hand ? vec3(.026) : vec3(.048), base, metal);
    vec3 R = reflect(-view, n); float nv = sat(dot(n, view)); float grazing = pow(1. - nv, 4.);
    vec3 env = mix(vec3(.09, .098, .125), vec3(.40, .50, .64), smoothstep(-.42, .54, R.z));
    env += vec3(.96, .94, .93) * lobe(R, vec3(-.22, -.76, .78), mix(22., 3., rough));
    env += vec3(.69, .85, 1.) * lobe(R, vec3(.72, .61, .75), mix(40., 5., rough)) * 1.8;
    env += vec3(.93, .57, .34) * lobe(R, vec3(-1., .59, .13), mix(29., 5., rough)) * .75;
    env *= .60 + .4 * sh;
    vec3 lit = (c * (.31 + .13 * n.z) * vec3(.92, .98, 1.08) + env * mix(f, vec3(.76), grazing * (1. - rough * .73))) * ao;
    float wrap = hand ? .32 : .04;
    lit += skinLight(n, l, view, vec3(1.36, 1.20, 1.06), c, max(rough, .42), f, wrap) * (.08 + .92 * sh);
    lit += skinLight(n, normalize(vec3(.39, .83, .74)), view, vec3(.56, .74, 1.08), c, max(rough, .46), f, .06) * (.4 + .6 * grazing);
    lit += skinLight(n, normalize(vec3(-.85, .34, .08)), view, vec3(.40, .24, .14), c, max(rough, .55), f, .08) * .56;
    if(hand) lit = lit * vec3(1.0, .959, .934) + vec3(1., .32, .18) * .042 * max(0., -dot(n, l)) * (1. - sh) + .026 * grazing;
    rgb = vec4(lit * ao, 1.);
}"""

zvs = """#version 430
in vec3 pos; uniform mat4 m; uniform mat4 sun;
void main(){ gl_Position = sun * m * vec4(pos, 1.); }"""

quad = """#version 430
out vec2 st;
void main(){ st = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2); gl_Position = vec4(st * 2. - 1., 0, 1); }"""

resolve = """#version 430
in vec2 st;
layout(binding=0) uniform sampler2D lit;
layout(binding=1) uniform sampler2D z;
layout(binding=2) uniform sampler2D sky;
uniform mat3 map;
uniform vec2 sep;
uniform float dz;
out vec4 color;
float dist(vec2 t){ return dz / (1. - texture(z, t).r * (1. - dz / 240.)); }
vec3 process(vec2 uv, vec3 bg){
    float d = dist(uv);
    if(d > 220.) return bg;
    vec3 lum = texture(lit, uv).rgb;
    float occ = 0.;
    for(int i = 0; i < 12; i++){
        float a = 2.39996 * i; vec2 off = vec2(cos(a), sin(a)) * sep * (2. + i * 1.89) * (39. / max(d, 18.));
        float u = d - dist(uv + off); float v = d - dist(uv - off);
        occ += smoothstep(.032, .58, max(u, v)) * (1. - smoothstep(2.1, 5.4, max(u, v))) * smoothstep(-.4, .42, u + v);
    }
    lum *= 1. - occ * (.55 / 12.);
    lum *= 1.14;
    vec3 t = lum * (1. + lum * .19) / (lum + .92);
    return pow(max(t, vec3(0.)), vec3(.4545));
}
void main(){
    vec2 p=(st-.5);
    vec3 bg=mix(vec3(.065,.097,.134),vec3(.260,.338,.407),.97*exp(-dot(p*vec2(1.5,1.3),p*vec2(1.5,1.3))*2.4));
    bg+=vec3(.045,.044,.035)*smoothstep(.02,.69,st.y)*exp(-6.*pow(abs(p.x+.16),2.));
    bg+=(fract(52.982*fract(dot(gl_FragCoord.xy,vec2(.06711,.00584))))-.5)/260.;

    vec2 t = sep * .5;
    vec3 col = (process(st - t, bg) + process(st + t, bg) + process(st + vec2(-t.x, t.y), bg) + process(st + vec2(t.x, -t.y), bg)) * .25;
    col *= 1.015 - .20 * dot(st - .5, st - .5);
    color = vec4(col, 1);
}"""

prog = ctx.program(vertex_shader=vs, fragment_shader=fs)
zprog = ctx.program(vertex_shader=zvs, fragment_shader='#version 430\nvoid main(){}')
finish = ctx.program(vertex_shader=quad, fragment_shader=resolve)
fsq = ctx.vertex_array(finish, [])

def write_mat(u, m):
    u.write(np.ascontiguousarray(m.T, dtype='f').tobytes())

@njit(cache=True)
def calc_normals(p, tri, out, verts, ids):
    out[:] = 0.
    for a, b, c in tri:
        ax, ay, az = p[b, 0] - p[a, 0], p[b, 1] - p[a, 1], p[b, 2] - p[a, 2]
        bx, by, bz = p[c, 0] - p[a, 0], p[c, 1] - p[a, 1], p[c, 2] - p[a, 2]
        x = ay * bz - az * by; y = az * bx - ax * bz; z = ax * by - ay * bx
        for i in (a, b, c):
            out[i, 0] += x; out[i, 1] += y; out[i, 2] += z
    for k, i in enumerate(ids):
        for j in range(3):
            verts[k, j] = p[i, j]; verts[k, j + 3] = out[i, j]

class HandDraw:
    def __init__(self):
        me = F_v9
        vi = me['vi']; tri = me['tri']; mi = me['mid']
        _, idx, remap = np.unique(np.column_stack((vi, me['uv'])), axis=0, return_index=True, return_inverse=True)
        tri = remap.ravel()[tri]
        self.ids = vi[idx]
        self.buf = np.column_stack((np.zeros((len(idx),6)), me['uv'][idx])).astype('f')
        self.norm = np.zeros((vi.max()+1, 3), 'f')
        self.vbo = ctx.buffer(self.buf)
        self.zvao = ctx.vertex_array(zprog, [(self.vbo, '3f 20x', 'pos')], index_buffer=ctx.buffer(tri.astype('i')))
        self.vaos = []
        for j in range(len(me['ma'])):
            ib = ctx.buffer(tri[mi == j].astype('i'))
            self.vaos.append(ctx.vertex_array(prog, [(self.vbo, '3f 3f 2f', 'pos', 'no', 'uv')], index_buffer=ib))

    def update(self, p):
        calc_normals(p, faces, self.norm, self.buf, self.ids)
        self.vbo.write(self.buf)


    def paint(self):
        prog['kind'].value=1;prog['use_index_detail'].value=0
        for i,vao in enumerate(self.vaos):
            for j,tx in enumerate(textures[i+1]):tx.use(j)
            vao.render()
hands=HandDraw()
bundles=[]
body=np.load(D/'metal.npz')
for k in body.files:
    i,a=k.split('_')
    v=ctx.buffer(body[k])
    bundles.append((int(i),a,0,ctx.vertex_array(zprog,[(v,'3f 20x','pos')]),ctx.vertex_array(prog,[(v,'3f 3f 2f','pos','no','uv')])))
class Stage:
    def __init__(self, W=1280, H=720, ss=1.4):
        self.W, self.H = W, H
        self.hi = (int(W * ss), int(H * ss))
        self.z = ctx.depth_texture((2048, 2048))
        self.z.repeat_x = self.z.repeat_y = False
        self.light = ctx.framebuffer(depth_attachment=self.z)
        self.depth = ctx.depth_texture(self.hi)
        self.depth.compare_func = ''
        self.depth.filter = gl.NEAREST, gl.NEAREST
        self.col = ctx.texture(self.hi, 4, dtype='f2')
        self.col.filter = gl.NEAREST, gl.NEAREST
        self.scene = ctx.framebuffer([self.col], self.depth)
        self.output = ctx.simple_framebuffer((W, H), components=4)
        self.map0 = np.eye(3)
        l = unit(np.array([-.65, -.65, 1.]))
        x = unit(np.cross([0., 0., 1.], l)); y = np.cross(l, x)
        self.sun = np.eye(4); self.sun[:3, :3] = np.stack([x / 41., y / 41., -l / 87.])

    def frame(self, p, m, fov=78.0, custom_cam=None, use_drum=False):
        camera = custom_cam if custom_cam is not None else m[-2]
        near = 1.2; far = 240.0
        fy = self.W / (self.H * np.tan(np.radians(fov / 2.)))
        proj = np.array([[fy * self.H / self.W, 0, 0, 0], [0, fy, 0, 0],
                         [0, 0, -(far + near) / (far - near), -2 * far * near / (far - near)], [0, 0, -1, 0]])
        self.sun[:3, 3] = -self.sun[:3, :3] @ m[root, :3, 3]
        write_mat(zprog['sun'], self.sun); write_mat(prog['sun'], self.sun)
        write_mat(prog['vp'], proj @ inv(camera))
        prog['eye'].value = tuple(camera[:3, 3])
        hands.update(p)

        data = []
        for idx, atlas, mag_kind, zv, v in bundles:
            data.append((m[idx],zv,v,atlas))
        self.light.use(); self.light.clear()
        for r, zv, _, _ in data:
            write_mat(zprog['m'], r); zv.render()
        write_mat(zprog['m'], np.eye(4)); hands.zvao.render()

        self.scene.use(); self.scene.clear(); self.z.use(3)
        prog['kind'].value = 0
        for r, _, v, atlas in data:
            write_mat(prog['m'], r)
            for j, tx in enumerate(textures[atlas]):
                tx.use(j)
            v.render()
        write_mat(prog['m'], np.eye(4)); hands.paint()

        self.output.use(); self.output.clear()
        self.col.use(0); self.depth.use(1)
        finish['sep'].value = (1. / self.hi[0], 1. / self.hi[1])
        finish['dz'].value = near
        fsq.render(vertices=3)
        return np.frombuffer(self.output.read(components=3),np.uint8).reshape(self.H,self.W,3)[::-1].copy()

def look(loc,at):
    forward=unit(np.array(at)-np.array(loc))
    x=unit(np.cross(forward,[0,0,1]));y=np.cross(x,forward)
    cam=np.eye(4);cam[:3,:3]=np.stack([x,y,-forward],axis=1);cam[:3,3]=loc
    return cam
def view(mode,m):
    if mode=='fp':return m[-2],2*np.degrees(np.arctan(18./cams[0]))
    if mode=='side':return m[-1],2*np.degrees(np.arctan(18./cams[1]))
    if mode=='hammer':return m[root]@look((-28,8,6),(-.2,-2.6,1.45)),35.
    if mode=='hinge':return m[root]@look((29,24,18),(1,-4,1.6)),38.
    if mode=='clear':return look((-3.5,6.,10.5),(-3,-36,-6.15)),63.
    if mode=='raised':return look((-4.,6.,16.),(-3,-36,-8.5)),63.
    if mode=='full':return look((6.,14.,21.),(4,-36,-11.)),69.
    pivot=m[root,:3,3]+m[root,:3,:3]@np.array([0.,-3.,1.])
    if mode=='chase':return look(pivot+np.array([9.,30.,21.]),pivot),58.
    if mode=='crane':return look(pivot+np.array([20.,15.,29.]),pivot),60.
    if mode=='top':return look(pivot+np.array([0.,7.,39.]),pivot),57.
    if mode=='cover':return look(pivot+np.array([-13.,29.,22.]),pivot),58.
    if mode=='reach':return look((21,1,26),(.2,-33,-12)),80.
    if mode=='track':return look((33.,12.,25.),np.array((1,-35,-8.))*.55+m[root,:3,3]*.45),64.
    if mode=='left':return look((58,4,20),np.array((1,-35,-10.))*.45+m[root,:3,3]*.55),56.
    if mode=='right':return look((-54.,8.,24.),np.array((-7,-38,-7.))*.45+m[root,:3,3]*.55),59.
    if mode=='wide':return look((56,38,21),(0,-33,-12)),61.
    if mode=='hero':return m[root]@look((38,15,12),(0,-7,-.25)),49.
    raise KeyError(mode)
def draw(st,key,frame,mode='fp'):
    p=key['p'][frame];m=key['m'][frame]
    cam,fov=view(mode,m)
    return st.frame(p,m,fov,cam)
if __name__=='__main__':
    st=Stage(288,162,1.35)
    sheet=[]
    for key,items in [('draw_first',[54,81]),('melee_hit_01',[10,16,23]),('melee_hit_02',[10,16]),('melee_hit_03',[14,22]),('charge_hip',[0])]:
        x=dict(np.load(D/(key+'.npz')))
        for f in items:sheet.append(np.hstack([draw(st,x,f,k) for k in ['crane','top','chase','cover']]))
    Image.fromarray(np.vstack(sheet)).save(D/'take3.jpg',quality=91)
