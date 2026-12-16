// Print the forge catalog with the same binding, margins and live folio positions as the other editions.
const path=require('node:path');
const fs=require('node:fs');
module.exports=function forgeEdition(api){
    const {items,table,formulas,url,data,seal,deco,pad,heading,title,footer,pair,rune,formula,series,titleOfSeries}=api;
    const single=series==='OneHanded';
    const first=single?5:3;
    const forge=table('forging-recipes');
    const illustrations=new Map(forge.recipes.map(r=>[r.output,items['craft_plan_'+r.id]?.craft_icon||r.mold]));
    const art=id=>url(data,illustrations.get(id)||items[id].ue_icon||items[id].icon);
    function bill(recipe){
        const metal=recipe.fixed_metal;
        const fixed=recipe.inputs[0];
        const cell=(id,name,units)=>'<div class="material"><img src="'+art(id)+'"><span>'+name+'</span><b>×'+units+'</b></div>';
        const steps=forge.metals.map((m,j)=>{
            const caption=metal?(recipe.metal_count+j*recipe.metal_step)+' 块':items[m.item].name;
            return '<span>'+caption+'<b>+'+Math.round(100*m.damage_bonus)+'%</b></span>';
        });
        return '<div class="bill"><h3>制作用料<small>'+(metal?'魔晶锭每加 2 块提升一档':'金属锭须选同一种')+'</small></h3>'+
            '<div class="bill-grid">'+cell(metal||forge.metals[0].item,metal?'魔晶锭':'金属锭',recipe.metal_count+(metal?' 起':''))+
            cell(fixed.item,items[fixed.item].name,fixed.count)+'</div>'+
            '<div class="ladder"><label>材质<br>保底</label>'+steps.join('')+'</div></div>';
    }
    function spread(page,i){
        const item=items[page.id],recipe=forge.recipes.find(r=>r.output===page.id);
        const plan=items['craft_plan_'+recipe.id];
        if(plan.craft_output!==page.id)throw Error('Unbound forge plan '+page.id);
        const type=single?titleOfSeries:recipe.blank==='warhammer'?'双手锤':item.weaponTypeTag;
        const left='<section class="leaf intro"><div class="lead"><div class="eyebrow">卷一　·　近战武器</div>'+
            '<h1 class="'+(item.name.length>7?'long':'')+'">'+item.name+'</h1><div class="submeta">'+type+
            '　·　图稿 '+pad(i+1)+'</div></div>'+deco.separator()+
            '<div class="drawing">'+seal()+'<img src="'+art(page.id)+'"></div>'+
            '<div class="blurb"><h3>'+rune+'基础介绍</h3><p>'+page.intro+'</p></div>'+footer(titleOfSeries,first+2*i,true)+'</section>';
        const right='<section class="leaf right spec">'+title(item.name)+pair('装备类型',type,'制作地点',plan.craft_station)+
            bill(recipe)+heading('基本属性','原装')+formula(formulas[page.id])+
            pair('攻击间隔',+item.attack_seconds.toFixed(3)+' 秒','攻击距离',item.melee_reach_cm+' 厘米','metrics')+
            heading('特性')+'<section class="trait"><strong>'+page.trait+'</strong><p>'+page.detail+'</p></section>'+
            footer('属性与特性',first+1+2*i,false)+'</section>';
        return '<main class="spread rifle forge" id="s'+i+'">'+deco.engraving()+left+right+'</main>';
    }
    async function icons(browser,src,out,sheets,ready){
        const cols=single?3:5;
        const file=path.join(src,series+'Icons.html');
        const name='T_Workshop_'+series+'Icons';
        const html='<meta charset="utf-8"><style>*{margin:0}body{display:grid;grid-template-columns:repeat('+cols+',256px)}img{width:256px;height:320px;object-fit:contain}</style>'+
            sheets.map(p=>'<img src="'+art(p.id)+'">').join('');
        fs.writeFileSync(file,'<!doctype html>'+html);
        const index=await browser.newPage({viewport:{width:256*cols,height:320*Math.ceil(sheets.length/cols)}});
        await ready(index,file);
        await index.screenshot({path:path.join(out,name+'.png'),omitBackground:true});
        await index.close();
        return {name};
    }
    return {spread,icons};
};
