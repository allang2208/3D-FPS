// Render contact sheets only. Input passes are never modified.
const fs=require('fs'),path=require('path')
const {createCanvas,loadImage,GlobalFonts}=require('@napi-rs/canvas')
const home=process.argv[2],images={},prior=process.argv[3],revision=process.argv[4]==='R4'?'R4':process.argv[4]?'R3':prior?'R2':'R1'
GlobalFonts.registerFromPath('C:/Windows/Fonts/msyhbd.ttc','cn')
GlobalFonts.registerFromPath('C:/Windows/Fonts/consola.ttf','en')
const lime='#c3f53a', white='#f1f3f4',muted='#a4b0b7',orange='#ff783d'
let c
function box(x,y,w,h,color){c.fillStyle=color;c.fillRect(x,y,w,h)}
function studio(x,y,w,h){
 const g=c.createRadialGradient(x+w*.52,y+h*.38,1,x+w*.5,y+h*.5,w*.64)
 g.addColorStop(0,'#464e54');g.addColorStop(.58,'#282f34');g.addColorStop(1,'#13171a')
 box(x,y,w,h,g)
}
function text(str,x,y,size,color=white,font='cn',a='left'){
 c.font=size+'px "'+font+'"';c.textAlign=a;c.textBaseline='middle';c.fillStyle=color;c.fillText(str,x,y)
}
function output(can,name,pw){
 fs.writeFileSync(path.join(home,name+'.png'),can.toBuffer('image/png'))
 let thumb=createCanvas(pw,Math.round(pw*can.height/can.width)),gc=thumb.getContext('2d')
 gc.imageSmoothingEnabled=true;gc.imageSmoothingQuality='high'
 gc.drawImage(can,0,0,thumb.width,thumb.height)
 fs.writeFileSync(path.join(home,name+'_preview.png'),thumb.toBuffer('image/png'))
}
function base(height,name,sub){
 let can=createCanvas(2560,height);c=can.getContext('2d')
 box(0,0,2560,height,'#111619')
 for(const [i,fill] of [white,lime,orange].entries()){
  let x=56+35*i;c.fillStyle=fill;c.beginPath()
  for(const [u,v] of [[0,0],[26,0],[55,56],[29,56]])c.lineTo(x+u,40+v)
  c.closePath();c.fill()
 }
 text('DEB-01',213,68,62,lime,'en')
 text(name,497,68,49)
 text(sub,2502,69,33,muted,'en','right')
 box(56,134,2448,2,'#414a51')
 return can
}
function panel(id,x,y,w,h,caption,crop=null,color=lime){
 const im=images[id]
 let [u,v,a,b]=crop||[0,0,im.width,im.height]
 const scale=Math.min(a/w,b/h)
 studio(x,y,w,h)
 c.drawImage(im,u+(a-w*scale)/2,v+(b-h*scale)/2,w*scale,h*scale,x,y,w,h)
 box(x,y+h,9,58,color);text(caption,x+28,y+h+31,36)
}
async function run(){
 for(const key of fs.readdirSync(path.join(home,'Passes')).filter(k=>k.endsWith('.png'))){
   const id=key.slice(0,-4),im=await loadImage(path.join(home,'Passes',key));images[id]=im
   if(['LOD0_Hero','LOD0_Port','LOD0_Other','Master_Hero','Master_Port','LOD0_Rear','Cull_Rear'].includes(id)){
     const can=createCanvas(im.width,im.height);c=can.getContext('2d')
     studio(0,0,im.width,im.height);c.drawImage(im,0,0)
     output(can,id,1440)
   }
 }
 if(revision==='R4'){
   const keys=['LOD0_TabDetail','LOD0_TabSide','LOD0_TabRear','LOD0_TabRight','LOD0_FrontCorner','LOD0_TailCorner','LOD0_PadCorner','Master_TabDetail','Master_TabRear','Master_TabSide']
   for(const key of keys){
     const im=images[key],can=createCanvas(im.width,im.height);c=can.getContext('2d')
     studio(0,0,im.width,im.height);c.drawImage(im,0,0);output(can,key,1344)
   }
   if(prior && ['LOD0_TabDetail','LOD0_TabRear'].every(name=>fs.existsSync(path.join(prior,'Passes',name+'.png')))){
   images.Prior=await loadImage(path.join(prior,'Passes','LOD0_TabDetail.png'))
   images.PriorRear=await loadImage(path.join(prior,'Passes','LOD0_TabRear.png'))
   const sheet=base(1944,'后拨片  /  边缘精修','PIT VIPER 2011    /    R3  VS  R4    /    LOD 0')
   const close=[270,238,1330,877]
   const rear=[416,405,1240,934]
   panel('Prior',56,175,1208,758,'R3    侧面轮廓',close,orange)
   panel('LOD0_TabDetail',1296,175,1208,758,'R4    端部圆角与底板收边',close)
   panel('PriorRear',56,1055,1208,764,'R3    左后视角',rear,orange)
   panel('LOD0_TabRear',1296,1055,1208,764,'R4    顶缘浅槽与弧面过渡',rear)
   output(sheet,'Compare',1480)
   }
   const views=base(1960,'后拨片  /  局部特写','PIT VIPER 2011    /    MODEL R4    /    LOD 0')
   const cells=[['FrontCorner','01   前端圆角'],['TailCorner','02   弧形顶缘与末端'],['PadCorner','03   底板与承托'],['TabRear','04   左后视角']]
   for(const [i,[key,label]] of cells.entries())panel('LOD0_'+key,56+(i%2)*1240,175+Math.floor(i/2)*885,1208,763,label)
   output(views,'Details',1440)
   console.log('DEB01 R4',home)
   return
 }
 if(revision==='R3'){
   const ref=await loadImage(process.argv[4])
   const r2=await loadImage(path.join(prior,'Passes','LOD0_Port.png'))
   const r2rear=await loadImage(path.join(prior,'Passes','LOD0_Rear.png'))
   images.Reference=ref;images.R2=r2;images.R2rear=r2rear
   // Match the reference seam and medallion using the actual camera projection.
   const unit=1768/64.09, oldUnit=2440/284
   const crop=(x,y,w,h)=>[884+(25.97632+(x-885.60)*.2465-42.839)*unit,731-(12.61+(214.8-y)*.24085-7.262)*unit,w*.2465*unit,h*.24085*unit]
   const oldcrop=(x,y,w,h)=>[1220+(25.97632+(x-885.60)*.2465+43.24)*oldUnit,752-(12.61+(214.8-y)*.24085+34.43)*oldUnit,w*.2465*oldUnit,h*.24085*oldUnit]
   let sheet=base(1152,'后拨片  /  侧面轮廓','PIT VIPER 2011    /    DEB-01    /    R3')
   const area=[876,183,195,144]
   panel('Reference',56,180,1208,860,'原始参考图',area,orange)
   panel('LOD0_TabSide',1296,180,1208,860,'R3    游戏模型 · 正侧视图',crop(...area))
   output(sheet,'Reference_R3',1440)
   sheet=base(2088,'后拨片  /  版本对照','PIT VIPER 2011    /    R2  VS  R3    /    LOD 0')
   const range=[860,162,216,165]
   panel('R2',56,180,1208,842,'R2    斜臂与外露圆轴',oldcrop(...range),orange)
   panel('LOD0_TabSide',1296,180,1208,842,'R3    低弧拨片与圆角底板',crop(...range))
   const rear=[732,342,868,627]
   panel('R2rear',56,1138,1208,842,'R2    左后视角',rear,orange)
   panel('LOD0_Rear',1296,1138,1208,842,'R3    左后视角',rear)
   output(sheet,'Compare',1440)
   for(const key of ['LOD0_TabDetail','LOD0_TabSide','LOD0_TabRear','LOD0_TabRight','Master_TabDetail','Master_TabSide','Master_TabRear']){
     const im=images[key],can=createCanvas(im.width,im.height);c=can.getContext('2d')
     studio(0,0,im.width,im.height);c.drawImage(im,0,0);output(can,key,1344)
   }
   console.log('DEB01 R3',home)
   return
 }
 let can=base(2020,'近景细节','PIT VIPER 2011    /    MODEL '+revision+'    /    LOD 0')
 for(const [i,[view,desc]] of [['Nose','01   前端覆套与双斜槽'],['Rear','02   左后套筒与照门座'],['Display','03   烟色视窗与侧拨片'],['Grip','04   握把分区与点纹']].entries())
  panel('LOD0_'+view,56+(i%2)*1240,176+Math.floor(i/2)*920,1208,792,desc)
 output(can,'Details',1440)
 if(prior){
   can=base(2220,'修复对照','PIT VIPER 2011    /    R1  VS  R2    /    LOD 0')
   const samples=[
    ['Cull_Port',[1126,365,950,446],'单面模拟  ·  握把上框及护圈发黑','恢复上框、护圈和拨片边缘'],
    ['LOD0_Lever',[704,332,736,345],'底座遮挡圆饰','底座内收，圆饰居中'],
    ['LOD0_Nose',[405,494,698,327],'铭文下半部截断','铭文与斜线对齐，避开倒角']
   ]
   for(const [i,[id,rect,before,after]] of samples.entries()){
      const y=172+i*678
      images.Before=await loadImage(path.join(prior,'Passes',id+'.png'))
      panel('Before',56,y,1208,565,'R1    '+before,rect,orange)
      panel(id,1296,y,1208,565,'R2    '+after,rect,lime)
   }
   delete images.Before
   output(can,'Compare',1440)
 }else{
 can=base(2220,'局部检查','PIT VIPER 2011    /    MODEL '+revision+'    /    INSPECTION')
 const rows=[
   ['LOD0_Port','Cull_Port',[1126,365,950,446],'握把上框与护圈  ·  常规渲染','单面模拟  ·  上框及护圈发黑'],
   ['Master_Lever','LOD0_Lever',[704,264,736,345],'高模  ·  握把上方圆饰','游戏网格  ·  底座遮住圆饰'],
   ['Master_Nose','LOD0_Nose',[405,494,698,327],'高模  ·  下缘铭文完整','游戏网格  ·  铭文下半部截断']
 ]
 for(const [i,[l,r,rect,a,b]] of rows.entries()){
    const y=172+i*678
    panel(l,56,y,1208,565,'0'+(i+1)+'   '+a,rect)
    panel(r,1296,y,1208,565,b,rect,orange)
 }
 output(can,'Inspection',1440)
 }
 can=base(2110,'左右侧视','PIT VIPER 2011    /    MODEL '+revision+'    /    LOD 0')
 for(const [i,view] of ['Port','Other'].entries()){
    const im=images['LOD0_'+view]
    const w=1504,h=w*im.height/im.width,x=528,y=166+i*962
    studio(56,y,2448,h)
    c.drawImage(im,x,y,w,h)
    text(i?'右侧':'左侧',118,y+93,48,lime)
    text(i?'RIGHT':'LEFT',118,y+159,34,muted,'en')
 }
 output(can,'Sides',1440)
 console.log('DEB01',Object.keys(images).length,'render passes')
}
run().catch(e=>{console.error(e);process.exitCode=1})
