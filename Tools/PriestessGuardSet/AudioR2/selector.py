"""Local selection page using the R9 pose viewer and the guard's WhirlwindWake strips."""
import json,shutil
def make_selector(here,prior,folder,info,wake):
    shutil.copyfile(prior/'guard.js',folder/'guard.js')
    (folder/'wake.js').write_text('window.pgWake='+json.dumps(wake,separators=(',',':'))+';',encoding='utf8')
    s=(here.parent/'AudioR1/audition.html').read_text('utf8')
    s=s.replace('FOLEY　 01','HALBERD　 02').replace('重铠与长戟 / R1','长戟破风 / R2')
    s=s.replace('祭师守卫</h1>','祭师守卫 · 长戟破风</h1>')
    s=s.replace('<script src="guard.js">','<script src="wake.js"></script><script src="guard.js">')
    s=s.replace("tracks=['A','B','C','D']","tracks=['A','B','C','D','MIX']")
    s=s.replace('current=0, which','current=meta.scenes[11].t, which').replace('anchor=0;','anchor=11;')
    s=s.replace('set(0);','set(4);')
    s=s.replace("['沉实板甲 · 皮带收紧','锁甲窸窣 · 明亮锋刃','盔内气息 · 晶坠余振','低沉重步 · 强力收势']",
       "['短促风切 · 杆身发力','亮刃掠过 · 锋利尾音','双圈刃光 · 回旋余风','厚重风压 · 近身骤停','A 直刺 · B 扫 · C 旋 · D 重招']")
    s=s.replace('<label><input type="checkbox" id="contact" checked>命中层</label>',
     '<select id="contact" aria-label="声部"><option value="">完整命中</option><option value="_Air">挥空</option><option value="_Wind">只听风和刃光</option></select>')
    s=s.replace("($('contact').checked?'':'_Air')","$('contact').value")
    s=s.replace("const k=tracks[group];solo=new Audio", """const role=$('select').value;
    const attack=Object.keys(meta.picks).find(k=>role.startsWith(k))||({SpinHit1:'Whirlwind',SpinHit2:'Whirlwind',ChargeHit:'ChargeThrust'})[role];
    const k=!attack?'A':(group===4?meta.picks[attack]:tracks[group]);solo=new Audio""")
    s=s.replace("if(k==='ChargeThrust')","if(k==='ChargeThrust')")
    s=s.replace('关掉命中层，可单听动作和破风。','只听风时，非攻击段静音。步态使用同一套玩家重甲录音。')
    s=s.replace("if(playing&&$('loop').checked)", """if(sound.readyState&&playing&&$('contact').value==='_Wind' && (t<scenes[11].t||t>=scenes[16].t)){
      anchor=11;seek(scenes[11].t);t=now()}
    if(playing&&$('loop').checked)""")
    s=s.replace("if(e.target.nodeName==='SELECT')return;","if(e.target.nodeName==='SELECT'&&e.code==='Space')return;")
    s=s.replace("if(n>=0)set(n);","if(n>=0)set(n);if(e.code==='KeyM')set(4);")
    s=s.replace('A / B / C / D 键','A / B / C / D / M 键')
    s=s.replace('PREVIEW_ABCD.mp3">四组快听','WIND_ABCD.mp3">四组风声').replace('GAIT_ABCD.mp3">步态','ARMOR.mp3">重甲')
    s=s.replace('DEATH_ABCD.mp3">落戟','R1_R2.mp3">新旧对照')
    s=s.replace('省略位移和布料模拟','旋风刃光按原轨迹近似，省略位移和布料模拟')
    s=s.replace('const stride=G.bones*12;',"""const stride=G.bones*12;
 const baseVA=gl.getParameter(gl.VERTEX_ARRAY_BINDING),baseV=gl.getParameter(gl.ARRAY_BUFFER_BINDING);
 const wake=window.pgWake;
 let drawFx=()=>{};
 if(wake){
   let xy=[];
   for(const strip of wake.strips){
     const [,tint,life]=wake.layers[strip.kind];
     const add=(i,j)=>xy.push(...strip.edges[i][j],...tint,strip.t[i],life);
     for(let i=1;i<strip.t.length;i++){add(i-1,0);add(i-1,1);add(i,0);add(i,0);add(i-1,1);add(i,1)}
   }
   const vs2=`#version 300 es
    precision highp float;
    layout(location=0) in vec3 p;
    layout(location=1) in vec3 col;
    layout(location=2) in vec2 span;
    uniform vec4 cam; uniform vec2 at;
    out vec3 color;
    void main(){
      float d=at.x-span.x, v=clamp(1.-d/span.y,0.,1.);
      float glow=smoothstep(-.12,.24,d)*smoothstep(24.,31.,span.x)*(1.-smoothstep(94.,105.,span.x));
      color=.41*sqrt(col)*glow*v*v;
      vec3 q=p-vec3(0.,at.y,89.);
      float a=cam.x,b=cam.y;
      vec3 x=vec3(-cos(a),sin(a),0.),z=vec3(sin(a)*cos(b),cos(a)*cos(b),sin(b)),y=cross(z,x);
      gl_Position=vec4(dot(q,x)/cam.z/cam.w,dot(q,y)/cam.z,-dot(q,z)/490.,1.);
    }`;
   const fs2=`#version 300 es
    precision highp float;
    in vec3 color; out vec4 frag;
    void main(){frag=vec4(color,clamp(max(color.r,max(color.g,color.b)),0.,1.));}`;
   let p=gl.createProgram();
   for(const [type,src] of [[gl.VERTEX_SHADER,vs2],[gl.FRAGMENT_SHADER,fs2]]){
    let sh=gl.createShader(type);gl.shaderSource(sh,src);gl.compileShader(sh);gl.attachShader(p,sh)}
   gl.linkProgram(p);
   if(gl.getProgramParameter(p,gl.LINK_STATUS)){
    let vao=gl.createVertexArray();gl.bindVertexArray(vao);
    gl.bindBuffer(gl.ARRAY_BUFFER,gl.createBuffer());gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(xy),gl.STATIC_DRAW);
    for(let n=0;n<3;n++){gl.vertexAttribPointer(n,n===2?2:3,gl.FLOAT,false,32,12*n);gl.enableVertexAttribArray(n)}
    const u=gl.getUniformLocation(p,'cam'),at=gl.getUniformLocation(p,'at');
    gl.bindVertexArray(baseVA);gl.bindBuffer(gl.ARRAY_BUFFER,baseV);
    drawFx=(frame,z,ratio)=>{
     gl.useProgram(p);gl.bindVertexArray(vao);gl.depthMask(false);gl.enable(gl.BLEND);gl.blendFunc(gl.ONE,gl.ONE);
     gl.uniform4f(u,az,tilt,z,ratio);gl.uniform2f(at,frame,wake.travel[frame]);
     gl.drawArrays(gl.TRIANGLES,0,xy.length/8);
     gl.disable(gl.BLEND);gl.depthMask(true);gl.useProgram(prog);gl.bindVertexArray(baseVA);gl.bindBuffer(gl.ARRAY_BUFFER,baseV)
    }
   }
 }""")
    s=s.replace('gl.UNSIGNED_INT,0)','gl.UNSIGNED_INT,0);if(k==="Whirlwind"&&frame>=24&&frame<126)drawFx(frame,Math.max(scale,202*c.height/c.width)/zoom,c.width/c.height)')
    s=s.replace('Whirlwind:153','Whirlwind:172')
    (folder/'index.html').write_text(s.replace('__DATA__',json.dumps(info,ensure_ascii=False)),encoding='utf8')
