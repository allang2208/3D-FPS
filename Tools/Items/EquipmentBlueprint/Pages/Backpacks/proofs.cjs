const fs=require('node:fs'),path=require('node:path');
module.exports=async({browser,plates,pages,src,review,html,url,files,ready,pad})=>{
    const tiles=plates.map((t,i)=>'<section><img src="'+url(review,t.proof)+'"><h2><small>'+pad(i+1)+'</small>'+t.title+
        '<span>新增 '+pages[i].total+' 格</span></h2></section>').join('');
    const intro='<header><div>林溪镇工坊藏稿　／　设计图册</div><h1>卷五　·　背包</h1>'+
        '<hr><p>七款独立图纸，按新增容量排列。<br>学习一款，收录一页。</p>'+
        '<p>每件用一匹自选面料。<br>皮革选同一级，金属锭选同一种。</p><div>裁缝工作台　·　裁剪仅记录评级</div></header>';
    const sheet=path.join(src,'Overview.html');
    fs.writeFileSync(sheet,html('@font-face{font-family:Wen;src:url("'+files.medium+'")}*{box-sizing:border-box;margin:0}'+
        'body{font-family:Wen;color:#f4dfb8;background:#1a282b;display:grid;grid-template-columns:1fr 1fr;padding:32px 36px 20px;gap:20px 32px;width:1600px}'+
        'header{padding:48px 44px 8px;text-align:center}header div{font-size:26px;color:#d3ab6f;letter-spacing:4px}h1{font-size:72px;letter-spacing:6px;margin:27px 0 20px}hr{border:0;height:7px;border-block:1.4px solid #bf9558}p{line-height:1.63;font-size:31px;margin:29px 0}'+
        'img{width:100%;display:block}section{min-width:0}h2{display:flex;align-items:center;font-size:31px;gap:19px;height:72px;letter-spacing:1.3px}span{margin-left:auto;color:#e8be85;font-size:26px}small{color:#be975d;font-size:28px}',intro+tiles));
    const page=await browser.newPage({viewport:{width:1600,height:1200}});
    await ready(page,sheet);
    await page.screenshot({path:path.join(review,'Overview.jpg'),type:'jpeg',quality:94,fullPage:true});
    await page.close();

    const tabs=plates.map((p,i)=>'<button aria-controls="spread" data-i="'+i+'">'+pad(i+1)+'　'+p.title+'</button>').join('');
    const images=plates.map(p=>'data:image/jpeg;base64,'+fs.readFileSync(path.join(review,p.proof)).toString('base64'));
    const style='*{box-sizing:border-box}body{margin:0;color:#f1dfbd;background:#192226;font:16px/1.45 "Microsoft YaHei",sans-serif}'+
        'nav{padding:12px;display:flex;flex-wrap:wrap;gap:6px;justify-content:center}button{cursor:pointer;background:#263135;color:inherit;border:1px solid #796447;padding:8px 11px;font:inherit}button:hover,button[aria-current=true]{background:#4d3923;border-color:#fbd084}'+
        'main{display:flex;flex-direction:column;align-items:center;margin:0 auto}img{max-width:99vw;max-height:calc(100vh - 158px);cursor:zoom-in}img.zoom{cursor:zoom-out;max-width:none;max-height:none;align-self:flex-start}footer{display:flex;align-items:center;gap:18px;justify-content:center;padding:12px;color:#dcc399;text-align:center}button:disabled{opacity:.38;cursor:auto}';
    const body='<nav>'+tabs+'</nav><main><img id="spread" alt="背包图稿"></main><footer><button id="prev">‹ 上一款</button><span id="current"></span><button id="next">下一款 ›</button></footer>'+
        '<script>const images='+JSON.stringify(images)+',tabs=[...document.querySelectorAll("nav button")],img=document.querySelector("#spread"),prev=document.querySelector("#prev"),next=document.querySelector("#next");'+
        'let at=0;function show(i){at=Math.max(0,Math.min(tabs.length-1,i));tabs.forEach((b,j)=>b.setAttribute("aria-current",at===j));img.className="";img.src=images[at];img.alt=tabs[at].textContent;prev.disabled=!at;next.disabled=at===tabs.length-1;document.querySelector("#current").textContent=(at+1)+" / 7　·　点击图页放大　·　左右键翻阅　·　页码仅作示意";window.scrollTo(0,0)}'+
        'tabs.forEach((b,i)=>b.onclick=()=>show(i));prev.onclick=()=>show(at-1);next.onclick=()=>show(at+1);img.onclick=()=>img.classList.toggle("zoom");document.onkeydown=e=>{if(e.key==="ArrowLeft")show(at-1);if(e.key==="ArrowRight")show(at+1);if(e.key==="Escape")img.className=""};show(0)</script>';
    fs.writeFileSync(path.join(review,'BackpacksFolio.html'),html(style,body));
};
