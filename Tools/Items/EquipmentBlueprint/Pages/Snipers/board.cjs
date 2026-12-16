/* Texture layout for a five-card matching puzzle, and the fixed-index 12 x 10 inventory sheet. */
const fs=require('node:fs'), path=require('node:path'), {pathToFileURL}=require('node:url');
const {chromium}=require('playwright');
const deco=require('../Engraved/ornaments.cjs');
const [src,edge]=process.argv.slice(2);
const project=path.resolve(__dirname,'../../../../..');
const url=(...args)=>pathToFileURL(path.join(...args)).href;
const icon=s=>url(project,'Content/ColdSteelData',s);
const plans=JSON.parse(fs.readFileSync(path.join(src,'plans.json'),'utf8'));
const paper=url(path.dirname(src),'20261212-Engraved/Art/Vellum.png');
const font=url(project,'Content/UI/CookingManual/Fonts/LXGWWenKai-Medium.ttf');
const seal=()=>'<svg viewBox="0 0 120 120">'+deco.rosette(60,60,118)+'</svg>';
const outline=[1,2,3,4,5].map(i=>'<div><span>'+seal()+'</span><b>0'+i+'</b></div>').join('');
const tiles=[1,2,3,4,5].map(i=>'<div><b>0'+i+'</b><span>◆</span></div>').join('');
const html='<!doctype html><meta charset="utf-8"><style>@font-face{font-family:Wen;src:url("'+font+'")}'+
 '*{box-sizing:border-box}body{margin:0;width:2048px;height:2048px;background:#2a303a;font-family:Wen}'+
 '.board{position:absolute;left:32px;top:32px;width:1984px;height:864px;background:linear-gradient(#132e35e5,#0f2028eb),url("'+paper+'") center/cover;border:6px solid #c09349;outline:4px solid #ac8647;outline-offset:-19px}'+
 'header,footer{position:absolute;top:8px;width:100%;text-align:center;color:#efd195;font-size:45px;letter-spacing:12px}footer{top:auto;bottom:12px;font-size:37px}'+
 '.sockets,.faces{position:absolute;display:flex}.sockets{top:116px;left:124px;width:1800px;height:696px;background:#10272a99;outline:4px double #94713e}.sockets div,.faces div{width:20%;display:grid;place-items:center;position:relative}'+
 '.sockets div{border:3px solid #bb904f88;background:radial-gradient(circle,#3a5458,#10282b)}.sockets span{width:238px;opacity:.52}.sockets b{position:absolute;bottom:55px;font-size:60px;letter-spacing:7px;color:#e2c78d}'+
 '.faces{top:1112px;left:64px;width:1920px;height:692px;background:url("'+paper+'") center/cover;outline:8px solid #bd954c}'+
 '.faces div{box-shadow:inset 0 0 0 8px #634426,inset 0 0 0 14px #d1a963,inset 0 0 0 21px #1f4249,inset 0 0 0 25px #bc9650}'+
 '.faces b{position:absolute;top:31px;color:#634628;font-size:49px;letter-spacing:5px}.faces span{position:absolute;bottom:29px;font-size:44px;color:#335356}'+
 '.faces img{position:absolute;inset:0;width:100%;height:100%;object-fit:contain;filter:drop-shadow(0 7px 6px #3b211d55)}'+
 '.star{position:absolute;left:680px;top:1178px;width:688px;opacity:.13}'+
 '</style><div class="board"><header>✦　林溪镇工坊　·　M24　✦</header><footer>图稿拼合　／　卷二</footer></div>'+
 '<div class="sockets">'+outline+'</div><div class="faces">'+tiles+'</div><div class="star">'+seal()+'</div>'+
 '<div class="faces" style="background:none;outline:none"><img src="'+icon(plans.craft_plan_assemble_m24.craft_icon)+'"></div>';
const css='body{margin:0;display:grid;grid-template-columns:repeat(12,320px);width:3840px;height:3200px;background:transparent}div{width:320px;height:320px;display:grid;place-items:center}img{width:312px;height:312px;object-fit:contain}';
const atlas='<!doctype html><meta charset="utf-8"><style>'+css+'</style><body>'+
 Object.values(plans).map(p=>'<div style="grid-column:'+(1+p.craft_plate%12)+';grid-row:'+(1+Math.floor(p.craft_plate/12))+'"><img src="'+icon(p.craft_icon)+'"></div>').join('')+'</body>';
async function main(){
 const b=await chromium.launch({executablePath:edge,headless:true,args:['--disable-gpu','--no-first-run','--disable-background-networking']});
 try {
   for(const [name,content,width,height,alpha] of [['T_ProofMat',html,2048,2048,false],['T_Workshop_Equipment120',atlas,3840,3200,true]]){
     const file=path.join(src,name+'.html');
     fs.writeFileSync(file,content);
     const page=await b.newPage({viewport:{width,height}});
     await page.goto(url(file));await page.evaluate(async()=>{await document.fonts.ready;await Promise.all(Array.from(document.images,i=>i.decode()))});
     await page.screenshot({path:path.join(src,'Spreads',name+'.png'),omitBackground:alpha});
     await page.close();
     console.log('EXPORTED',name);
   }
 } finally {await b.close();}
}
main().catch(e=>{console.error(e);process.exitCode=1});
