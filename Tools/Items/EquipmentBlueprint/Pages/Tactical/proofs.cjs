const fs=require('node:fs'),path=require('node:path');
module.exports=async function proofs({browser,plates,pages,collections,src,review,html,url,files,ready,pad,bookName,family}){
    const faces=pages.filter(p=>p.part===undefined).map(p=>p.idx);
    const style='@font-face{font-family:Wen;src:url("'+files.medium+'")}*{box-sizing:border-box;margin:0}'+
        'body{background:'+(bookName==='Work'?'#203744':bookName==='Marksman'?'#1c3028':bookName==='Heavy'?'#242d36':bookName==='Magic'?'#20243a':'#12282b')+';font-family:Wen;color:#f3d9ac;padding:34px;display:grid;gap:22px;grid-template-columns:1fr 1fr}'+
        'header{grid-column:span 2;border:1.5px solid #c59c5e;display:flex;align-items:center;justify-content:space-between;padding:19px 50px;letter-spacing:5px;font-size:31px}'+
        'b{font-weight:400;font-size:49px;color:#f6e6c6}figure{display:block}img{width:100%;display:block}';
    const board=await browser.newPage({viewport:{width:2048,height:800}});
    async function sheet(indices,stem,headline,description){
        const file=path.join(src,stem+'.html');
        const block='<header><span>林溪镇工坊</span><b>'+headline+'</b><span>'+description+'</span></header>'+
            indices.map(i=>'<figure><img src="'+url(review,plates[i].proof)+'"></figure>').join('');
        fs.writeFileSync(file,html(style+(indices.length===1?'figure{grid-column:span 2}':''),block));
        await ready(board,file);
        await board.screenshot({path:path.join(review,stem+'.jpg'),type:'jpeg',quality:95,fullPage:true});
        // Make the whole illustration clickable at any viewport width.
        const bounds=await board.locator('figure img').evaluateAll(images=>images.map(image=>{
            const box=image.getBoundingClientRect(),root=document.documentElement;
            return [box.left/root.scrollWidth,box.top/root.scrollHeight,box.width/root.scrollWidth,box.height/root.scrollHeight];
        }));
        return {file:stem+'.jpg',indices,bounds};
    }
    let menu=await sheet(faces,'Overview','卷四　·　'+family+'防具',bookName==='Work'?'户外工作套装　·　五件图稿':bookName==='Marksman'?'两套防具　·　十件图稿':'三套防具　·　独立腰带');
    for(const c of collections){
        const contact=await sheet(Array.from({length:6},(_,i)=>c.start+i),'Set_'+pad(c.order),c.group.name,'套装与五个部位');
        if(faces.length===1)menu=contact;
    }
    const jump=(target,x,y,w,h)=>'<a class="target" href="#p'+target+'" style="left:'+100*x/2048+'%;top:'+100*y/1536+
        '%;width:'+100*w/2048+'%;height:'+100*h/1536+'%" aria-label="'+plates[target].title+'"></a>';
    const book=pages.map(p=>{
        let links='';
        if(p.part!==undefined){
            p.group.pieces.forEach((_,i)=>links+=jump(p.start+1+i,176+135*i,942,130,66));
            links+=jump(p.start,522,1312,190,54);
        }else{
            if(!p.belt)p.group.pieces.forEach((_,i)=>links+=jump(p.idx+1+i,1197,408+141*i,678,136));
            links+='<a class="target" href="#toc" aria-label="返回分目" style="left:25.49%;top:85.42%;width:9.28%;height:3.52%"></a>';
        }
        return '<section id="p'+p.idx+'"><img src="'+plates[p.idx].proof+'" alt="'+p.name+'">'+links+'</section>';
    }).join('');
    const top=faces.map(i=>'<a href="#p'+i+'">'+plates[i].title+'</a>').join('');
    const navcss='*{box-sizing:border-box}body{margin:0;background:#142427;color:#f6deb1;font:16px system-ui}nav{display:flex;align-items:center;justify-content:center;gap:18px;padding:12px;flex-wrap:wrap}a{color:#ebd4aa;text-decoration:none;padding:6px}a:hover,a:focus-visible{color:white;outline:2px solid #e7b75b}section{display:none;position:relative;margin:auto;width:min(100%,2048px)}img{width:100%;display:block}section:target,body:not(:has(section:target)) section:first-of-type{display:block}a.target{position:absolute;padding:0}a.target:hover{background:#e5b05918;outline:3px solid #dcaf50}';
    const cover='<section id="toc"><img src="'+menu.file+'" alt="'+family+'防具总览">'+menu.indices.map((i,j)=>{
        const [x,y,w,h]=menu.bounds[j].map(v=>v*100);
        return '<a class="target" href="#p'+i+'" aria-label="'+plates[i].title+'" style="left:'+x+'%;top:'+y+'%;width:'+w+'%;height:'+h+'%"></a>';
    }).join('')+'</section>';
    const script='<script>function selectPage(i){location.hash=i<0?"toc":"p"+Math.min('+(pages.length-1)+',i)}function index(){return location.hash.startsWith("#p")?Number(location.hash.slice(2)):-1}addEventListener("keydown",e=>{if(e.key==="ArrowRight")selectPage(index()+1);if(e.key==="ArrowLeft")selectPage(index()-1);if(e.key==="Escape")location.hash="toc"});onhashchange=()=>scrollTo(0,0);</script>';
    const contents=html(navcss,'<nav><a href="#toc">'+family+'总览</a><a href="#" onclick="selectPage(index()-1);return false">‹ 上一页</a>'+top+'<a href="#" onclick="selectPage(index()+1);return false">下一页 ›</a></nav>'+cover+book+script);
    fs.writeFileSync(path.join(review,'index.html'),contents);
    const portable=contents.replace(/<img src="([^"]+\.jpg)"/g,(_,file)=>'<img src="data:image/jpeg;base64,'+fs.readFileSync(path.join(review,file)).toString('base64')+'"');
    fs.writeFileSync(path.join(review,bookName+'Folio.html'),portable);
};
