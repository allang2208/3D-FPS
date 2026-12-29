// Native design sheets. Set NODE_PATH to a local install of @napi-rs/canvas.
const fs=require('fs'), path=require('path');
const {createCanvas,loadImage,GlobalFonts,SvgExportFlag}=require('@napi-rs/canvas');
const [src,dest] = process.argv.slice(2);
const art=path.join(src,'Artwork','R5');
fs.mkdirSync(dest,{recursive:true});
const W=3600,H=2400,green='#b3e85b',white='#edf3ec',gray='#a2b1b1',dim='#839393',rule='#405152';
const fonts={title:'msyhbd.ttc',plain:'msyh.ttc',cond:'bahnschrift.ttf',mono:'consola.ttf',bold:'consolab.ttf'};
for(const [name,file] of Object.entries(fonts))GlobalFonts.registerFromPath('C:/Windows/Fonts/'+file,name);
const sources={},images=['Port','Reverse','Crown','Fore','Beauty','Flutes','Shoulder','Length','Glance'];
let c;
function rect(x,y,w,h,fill){c.fillStyle=fill;c.fillRect(x,y,w,h)}
function pathline(pts,tint=rule,lw=2,fill=false){
  c.beginPath();pts.forEach(([x,y],i)=>i?c.lineTo(x,y):c.moveTo(x,y));
  if(fill){c.closePath();c.fillStyle=tint;c.fill()}else{c.lineWidth=lw;c.strokeStyle=tint;c.stroke()}
}
function line(x,y,X,Y,color=rule,w=2){pathline([[x,y],[X,Y]],color,w)}
function cross(x,y,d=15,col=dim){line(x-d,y,x+d,y,col,2);line(x,y-d,x,y+d,col,2)}
function type(str,x,y,size,font='mono',color=white,align='left',spacing=0){
 c.save();c.font=size+'px "'+font+'"';c.textBaseline='middle';c.fillStyle=color;
 if(!spacing){c.textAlign=align;c.fillText(str,x,y)}
 else{
   const chars=Array.from(str),widths=chars.map(t=>c.measureText(t).width),total=widths.reduce((a,b)=>a+b,0)+(chars.length-1)*spacing;
   let left=align==='left'?x:align==='center'?x-total/2:x-total;
   chars.forEach((ch,i)=>{c.fillText(ch,left,y);left+=widths[i]+spacing})
 }
 c.restore()
}
function mark(x,y,h){
 c.save();c.translate(x,y);c.scale(h/110,h/110);
 for(const s of [-1,1]){
  c.save();c.scale(s,1);
  pathline([[2,29],[25,-37],[46,-37],[6,48]],green,1,true)
  pathline([[0,6],[7,-16],[18,-37],[10,1]],white,1,true)
  c.restore()
 }
 c.restore()
}
function stage(i,cn,en){
 const g=c.createRadialGradient(1900,875,55,1800,1120,2150);g.addColorStop(0,'#2b373a');g.addColorStop(.54,'#19242a');g.addColorStop(1,'#0c1315');
 rect(0,0,W,H,g);
 for(let x=0;x<W;x+=52)line(x,0,x,H,x%260===0?'#8bb6b312':'#8bb6b30a',1.5);
 for(let y=0;y<H;y+=52)line(0,y,W,y,y%260===0?'#8bb6b312':'#8bb6b30a',1.5);
 rect(0,0,W,238,'#0d1517');rect(0,2268,W,132,'#0c1416')
 line(115,236,3485,236,rule,2);line(115,2268,3485,2268,rule,2);
 mark(187,121,142)
 line(299,62,299,186,rule)
 type('剧毒蛇咬',354,118,108,'title',white,'left',7);
 type('VENOM BITE',916,118,68,'cond',green,'left',8);
 type('PIT VIPER 2011',2065,88,45,'bold',white,'right',3);
 type('传说改造 · 长管型',2065,158,32,'plain',gray,'right',8);
 line(2145,69,2145,177,rule)
 type(cn,3050,85,46,'title',white,'right',4);
 type(en,3050,158,29,'mono',gray,'right',3);
 line(3120,69,3120,177,rule)
 type('0'+i,3275,119,93,'cond',green,'center');
 type('/ 04',3432,128,38,'mono',gray,'center');
 for(let j=0;j<=64;j++){const x=115+j*3370/64;line(x,236,x,236+(j%8===0?24:9),j%8===0?dim:rule,2)}
 for(const x of [65,3535])for(let y=340;y<=2190;y+=185)cross(x,y,8,'#465453');
 for(const x of [65,3535])for(const y of [236,2268])cross(x,y,13,green);
 rect(115,2311,9,44,green)
 type('FPSGAME',153,2333,34,'bold',white,'left',4)
 type('WEAPON ART   /   MODEL R5',405,2333,32,'mono',gray,'left',2)
 type('VB–01 L',3478,2333,41,'bold',green,'right',4)
 type('PIT VIPER  2011    //    VENOM BITE',3146,2333,31,'mono',gray,'right',3);
 for(let j=0;j<19;j++)pathline([[1655+j*14,2350],[1672+j*14,2317]],j<6?green:rule,5)
}
function graphic(which,x,y,w){
 const im=sources[which],h=w*im.height/im.width;
 c.drawImage(im,x,y,w,h)
}
function label(x,y,num,cn,en){
 rect(x,y-24,72,48,green);
 type(num,x+36,y-1,30,'bold','#121b13','center');
 type(cn,x+96,y-1,37,'title',white,'left',2);
 type(en,x+128+cn.length*39,y,28,'mono',gray,'left',2)
}
function plateBorder(x,y,w,h){
 c.strokeStyle='#60706e';c.lineWidth=2;c.strokeRect(x,y,w,h)
 for(const i of [0,1])for(const j of [0,1]){const a=x+i*w,b=y+j*h;pathline([[a+(1-i*2)*32,b],[a,b],[a,b+(1-j*2)*32]],green,3)}
}
function macro(name,x,y,w,h,n,cn,en){
 const im=sources[name],sx=Math.max(w/im.width,h/im.height);
 c.save();c.beginPath();c.rect(x,y,w,h);c.clip();
 rect(x,y,w,h,'#111b1c');graphic(name,x+(w-sx*im.width)/2,y+(h-sx*im.height)/2,im.width*sx);
 c.restore();plateBorder(x,y,w,h);label(x,y+h+63,n,cn,en);
}
function callout(n,points){
 pathline(points,'#111b1ec9',6);
 pathline(points,'#b4d696',2.25);
 const [x,y]=points[0],[a,b]=points.at(-1);
 c.beginPath();c.arc(x,y,6.5,0,Math.PI*2);c.fillStyle=green;c.fill();
 c.beginPath();c.arc(a,b,34,0,Math.PI*2);c.fillStyle='#111a1c';c.fill();
 c.strokeStyle=green;c.lineWidth=2;c.stroke();type(n,a,b-1,35,'bold',green,'center')
}
function main(){
 stage(1,'加长型外观','LONG PROFILE   /   R5')
 graphic('Port',243,260,3150)
 callout('01',[[427,547],[273,366],[171,366]])
 callout('02',[[1527,581],[1724,345],[1898,345]])
 type('VB–01 L',131,1128,58,'bold',green,'left',3)
 type('左视图',482,1130,46,'title',white,'left',3)
 type('LEFT ELEVATION',696,1130,30,'mono',gray,'left',2)
 line(127,1220,2054,1220)
 macro('Flutes',128,1303,924,574,'01','枪口纵槽','FLUTED FINISH')
 macro('Shoulder',1104,1303,950,574,'02','过渡镶片','SATIN INLAY')
 type('石墨灰纵槽，前缘嵌入一圈细绿线。',128,2046,36,'plain',gray)
 type('斜切镶片衔接前段斜纹与绿色液芯。',1104,2046,36,'plain',gray)
}
function compare(){
 stage(2,'侧影长度对照','R4   /   R5    SAME SCALE')
 line(1802,325,1802,2198)
 line(115,1261,3485,1261)
 for(const [key,version,span,mid,cy] of [['Old','R4',259,-32.44,756],['Port','R5',280,-42.96,1760]]){
    const now=version==='R5'
    const im=sources[key]
    const place=(k,x,u,y,v)=>{
        const w=span*k,h=w*im.height/im.width
        graphic(key,x-(span/2+u-mid)*k,y-h/2+(v+34.406)*k,w)
    }
    label(124,cy-394,version,now?'加长前段':'原有前段',now?'EXTENDED PROFILE':'REFERENCE PROFILE')
    c.save();c.beginPath();c.rect(115,cy-311,1602,666);c.clip()
    rect(115,cy-311,1602,666,'#111c1e')
    c.save();c.setLineDash([12,12])
    for(const [u,tone] of [[-174.365,green],[-153.33,gray]]){
       const x=115+(u+182)*12
       line(x,cy-311,x,cy+355,tone,1.7)
    }
    c.restore()
    place(12,115,-182,cy+22,20.5)
    c.restore();plateBorder(115,cy-311,1602,666)
    type(now?'准星和斜纹整体前移，外露段换成带纵槽的深色饰面。':'灰线标记 R4 前缘，绿线标记 R5 前缘。',124,cy+428,38,'plain',now?white:gray)
    c.save();c.setLineDash([12,12])
    for(const [u,tone] of [[-174.365,green],[-153.33,gray],[88.45,dim]]){
       const x=3420+(u-88.45)*5.75
       line(x,cy-430,x,cy+438,tone,1.7)
    }
    c.restore()
    place(5.75,3420,88.45,cy,-34.406)
    type(version,2082,cy+154,65,'bold',now?green:white)
    type(now?'整枪侧影加长约 8.7%':'同尺度 · 尾端对齐',2083,cy+249,44,'title',white)
    type(now?'LONG PROFILE   /   +8.7%':'REFERENCE   /   100%',2084,cy+330,32,'mono',gray,'left',2)
 }
}
function ortho(){
 stage(3,'四向正交图','ORTHOGRAPHIC VIEWS');
 const baselines=[595,1588,1838,2088];c.save();c.setLineDash([12,17]);for(const y of baselines)line(115,y,3485,y,'#46585a',1.5);c.restore()
 for(const x of [115,1800,3485]){cross(x,595);cross(x,1498)}
 line(1800,324,1800,1465);line(112,1498,3484,1498);
 label(132,353,'01','左视图','LEFT');label(1910,353,'02','右视图','RIGHT');
 graphic('Port',108,422,1605);graphic('Reverse',1886,422,1605)
 line(2514,1532,2514,2225)
 label(132,1617,'03','俯视图','TOP');graphic('Crown',107,1680,2320);
 label(2620,1617,'04','正视图','FRONT');
 graphic('Fore',3072,1525,234)
 for(const x of [152,2380,2631,3470])cross(x,2188,11,gray)
 type('VB–01 L',2620,2011,36,'bold',green,'left',4);type('PIT VIPER',2620,2067,30,'mono',gray,'left',3)
}
function perspective(){
 stage(4,'立体外观与材质','FINISH & FORM');
 graphic('Beauty',990,281,2520)
 macro('Glance',126,461,822,486,'01','前段斜视','FOREBODY');
 macro('Length',126,1175,822,342,'02','侧面过渡','PROFILE');
 line(126,1803,948,1803);
 type('表面材质',128,1888,40,'title',white,'left',4)
 const names=['拉丝钛灰','橄榄绿缎面','翡翠液芯','哑黑微纹']
 const colors=['#808789','#627b39','#88df43','#333f43']
 names.forEach((q,i)=>{const x=128+i*242;rect(x,1975,201,52,colors[i]);type(q,x,2099,34,'plain',gray)})

}
async function build(){
 const {PDFDocument}=require('pdf-lib')
 const pdf=await PDFDocument.create();
 pdf.setTitle('剧毒蛇咬 · 长管型   /   VENOM BITE    •    Pit Viper 2011')
 pdf.setSubject('FPSGAME    /    Legendary finish, exterior model R5')
 pdf.setAuthor('FPSGAME')
 const old=path.join(path.dirname(src),'Concept_R4','Artwork')
 if(fs.existsSync(path.join(old,'Port.png')))sources.Old=await loadImage(path.join(old,'Port.png'))
 for(const name of images)sources[name]=await loadImage(path.join(art,name+'.png'));
 for(const [i,fn]of [main,compare,ortho,perspective].entries()){
    if(fn===compare&&!sources.Old)continue
    const stem='VB01L_R5_'+['Profile','Compare','Orthographic','Finish'][i];
    const canvas=createCanvas(W,H);c=canvas.getContext('2d');fn()
    const pixels=canvas.toBuffer('image/png');
    fs.writeFileSync(path.join(dest,stem+'.png'),pixels);
    const sheet=await pdf.embedPng(pixels)
    const page=pdf.addPage([1440,960])
    page.drawImage(sheet,{x:0,y:0,width:1440,height:960})
    const small=createCanvas(1440,960);c=small.getContext('2d');c.scale(.4,.4);fn()
    fs.writeFileSync(path.join(dest,stem+'_Preview.png'),small.toBuffer('image/png'))
    const svg=createCanvas(W,H,SvgExportFlag.ConvertTextToPaths);c=svg.getContext('2d');fn();
    fs.writeFileSync(path.join(src,stem+'.svg'),svg.getContent())
    console.log('BOARD',stem)
 }
 fs.writeFileSync(path.join(dest,'PitViper2011_VenomBite_R5.pdf'),await pdf.save())
}
build().catch(e=>{console.error(e);process.exitCode=1})
