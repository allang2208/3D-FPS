async function openStage(canvas){
 const source=window.TideScene
 const g=canvas.getContext('webgl2',{antialias:true,alpha:false,preserveDrawingBuffer:false})
 if(!g||!window.DecompressionStream)throw Error('需要支持 WebGL 2 的新版浏览器')
 const load=async code=>{
    const bin=atob(code),bytes=new Uint8Array(bin.length)
    for(let i=0;i<bin.length;i++)bytes[i]=bin.charCodeAt(i)
    return await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('deflate'))).arrayBuffer()
 }
 function shader(type,str){
   const s=g.createShader(type);g.shaderSource(s,str);g.compileShader(s)
   if(!g.getShaderParameter(s,g.COMPILE_STATUS))throw Error(g.getShaderInfoLog(s));return s
 }
 function program(v,f){
   const p=g.createProgram();g.attachShader(p,shader(g.VERTEX_SHADER,v));g.attachShader(p,shader(g.FRAGMENT_SHADER,f));g.linkProgram(p)
   if(!g.getProgramParameter(p,g.LINK_STATUS))throw Error(g.getProgramInfoLog(p));return p
 }
 const main=program(source.vs,source.fs),caster=program(source.vs,'#version 300 es\nprecision highp float;void main(){}')
 const floor=program('#version 300 es\nprecision highp float;out vec2 screenUV;void main(){vec2 q=vec2((gl_VertexID<<1)&2,gl_VertexID&2);screenUV=q*2.-1.;gl_Position=vec4(screenUV,.999,1.);}',source.floor)
 const loc=(p,name)=>g.getUniformLocation(p,name)
 const bind=(tex,i)=>{g.activeTexture(g.TEXTURE0+i);g.bindTexture(g.TEXTURE_2D,tex)}
 const param=(p,v)=>g.texParameteri(g.TEXTURE_2D,p,v)
 function texture(w,h,d,kind,type,data,filter,mip){
    const tex=g.createTexture();bind(tex,0)
    g.texImage2D(g.TEXTURE_2D,0,d,w,h,0,kind,type,data)
    param(g.TEXTURE_WRAP_S,g.CLAMP_TO_EDGE);param(g.TEXTURE_WRAP_T,g.CLAMP_TO_EDGE)
    param(g.TEXTURE_MIN_FILTER,mip?g.LINEAR_MIPMAP_LINEAR:filter);param(g.TEXTURE_MAG_FILTER,filter)
    if(mip)g.generateMipmap(g.TEXTURE_2D);return tex
 }
 const meshes=[]
 for(const m of source.models){
   const v=g.createBuffer(),index=g.createBuffer()
   g.bindBuffer(g.ARRAY_BUFFER,v);g.bufferData(g.ARRAY_BUFFER,await load(m.vertices),g.STATIC_DRAW)
   g.bindBuffer(g.ELEMENT_ARRAY_BUFFER,index);g.bufferData(g.ELEMENT_ARRAY_BUFFER,await load(m.triangles),g.STATIC_DRAW)
   const vaos=new Map()
   for(const p of [main,caster]){
     const vao=g.createVertexArray();g.bindVertexArray(vao)
     g.bindBuffer(g.ARRAY_BUFFER,v);g.bindBuffer(g.ELEMENT_ARRAY_BUFFER,index)
     let offset=0
     for(const [a,size] of [['restPos',3],['restNorm',3],['texcoord',2],['ids1',4],['ids2',4],['weight1',4],['weight2',4],['amount',1]]){
       let id=g.getAttribLocation(p,a)
       if(id>=0){g.enableVertexAttribArray(id);g.vertexAttribPointer(id,size,g.FLOAT,false,100,offset)}
       offset+=size*4
     }
     vaos.set(p,vao);g.bindVertexArray(null)
   }
   meshes.push({vaos,groups:m.groups})
 }
 g.pixelStorei(g.UNPACK_ALIGNMENT,1)
 const tex={},frames=[]
 for(const [id,maps] of Object.entries(source.textures)){
   tex[id]=[]
   for(const q of maps)tex[id].push(texture(q.w,q.h,g.RGB8,g.RGB,g.UNSIGNED_BYTE,new Uint8Array(await load(q.pixels)),g.LINEAR,true))
 }
 tex[3]=tex[1];tex[6].push(tex[4][1],tex[4][2])
 for(const d of source.poses)frames.push(new Float32Array(await load(d)))
 let bones=texture(3,source.count,g.RGBA32F,g.RGBA,g.FLOAT,null,g.NEAREST,false)
 const res=1536
 const shadow=texture(res,res,g.DEPTH_COMPONENT24,g.DEPTH_COMPONENT,g.UNSIGNED_INT,null,g.LINEAR,false)
 param(g.TEXTURE_COMPARE_MODE,g.COMPARE_REF_TO_TEXTURE);param(g.TEXTURE_COMPARE_FUNC,g.LEQUAL)
 const target=g.createFramebuffer()
 g.bindFramebuffer(g.FRAMEBUFFER,target);g.framebufferTexture2D(g.FRAMEBUFFER,g.DEPTH_ATTACHMENT,g.TEXTURE_2D,shadow,0)
 g.drawBuffers([g.NONE]);g.readBuffer(g.NONE)
 if(g.checkFramebufferStatus(g.FRAMEBUFFER)!==g.FRAMEBUFFER_COMPLETE)throw Error('深度缓冲区不可用')
 g.bindFramebuffer(g.FRAMEBUFFER,null)
 const vec=(yaw,elev)=>{
    const a=yaw*Math.PI/180,b=elev*Math.PI/180
    return [Math.sin(a)*Math.cos(b),Math.cos(a)*Math.cos(b),Math.sin(b)]
 }
 const dot=(v,t)=>v.reduce((acc,x,i)=>acc+x*t[i],0)
 function camera(yaw,elev,center,w,h){
    let n=vec(yaw,elev),r=vec(yaw+90,0),u=vec(yaw,elev+90)
    const rows=[r.map(x=>2*x/w),u.map(x=>2*x/h),n.map(x=>-x/240)]
    const mat=new Float32Array(16)
    for(let i=0;i<3;i++){for(let j=0;j<3;j++)mat[j*4+i]=rows[i][j];mat[12+i]=-dot(rows[i],center)}
    mat[15]=1;return {n,r,u,mat}
 }
 const sun=camera(-41,46,[0,2,78],312,326)
 for(const p of [main,caster,floor]){
    g.useProgram(p)
    g.uniform1i(loc(p,'rig'),0);g.uniform1i(loc(p,'carrier'),source.count-1)
    g.uniform1i(loc(p,'shadow'),1)
    g.uniformMatrix4fv(loc(p,'lightvp'),false,sun.mat)
 }
 g.useProgram(main);g.uniform3fv(loc(main,'key'),sun.n)
 ;['colour','bumps','orm'].forEach((key,i)=>g.uniform1i(loc(main,key),i+2))
 function stage(p){
    for(const m of meshes){
      g.bindVertexArray(m.vaos.get(p))
      let start=0
      for(const {slot,count} of m.groups){
          if(p===main){
            g.uniform1i(loc(p,'material'),slot)
            ;(tex[slot]||tex[4]).forEach((t,i)=>bind(t,i+2))
            if(slot===8){g.enable(g.BLEND);g.blendFunc(g.SRC_ALPHA,g.ONE_MINUS_SRC_ALPHA)}
          }
          if(p===main||![6,8].includes(slot))g.drawElements(g.TRIANGLES,count,g.UNSIGNED_INT,start)
          start+=count*4
      }
    }
    g.bindVertexArray(null);g.disable(g.BLEND)
 }
 g.enable(g.DEPTH_TEST);g.disable(g.CULL_FACE)
 return function paint(i,f,yaw,elev,span,center,points){
    const W=canvas.width,H=canvas.height
    const view=camera(yaw,elev,center,span*W/H,span)
    const len=source.count*12
    bind(bones,0);g.texSubImage2D(g.TEXTURE_2D,0,0,0,3,source.count,g.RGBA,g.FLOAT,frames[i].subarray(f*len,(f+1)*len))
    g.bindFramebuffer(g.FRAMEBUFFER,target);g.viewport(0,0,res,res);g.clear(g.DEPTH_BUFFER_BIT)
    g.useProgram(caster);g.uniformMatrix4fv(loc(caster,'vp'),false,sun.mat);stage(caster)
    g.bindFramebuffer(g.FRAMEBUFFER,null);g.viewport(0,0,W,H);g.clear(g.COLOR_BUFFER_BIT|g.DEPTH_BUFFER_BIT)
    bind(shadow,1);g.useProgram(floor)
    for(const [k,t]of [['camera',view.n],['horizontal',view.r],['vertical',view.u],['center',center],['toeA',points[10]],['toeB',points[11]]])g.uniform3fv(loc(floor,k),t)
    g.uniform2f(loc(floor,'extent'),span*.5*W/H,span*.5);g.drawArrays(g.TRIANGLES,0,3)
    g.useProgram(main);g.uniform3fv(loc(main,'camera'),view.n);g.uniformMatrix4fv(loc(main,'vp'),false,view.mat)
    stage(main)
 }
}
