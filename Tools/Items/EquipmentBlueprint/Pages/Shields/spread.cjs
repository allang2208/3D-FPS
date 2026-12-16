// One dedicated spread for the woodworking shield. The existing directory already has its icon.
module.exports=function shields(api){
    const {items,table,url,data,seal,deco,pad,heading,title,footer,pair,rune}=api;
    const recipes=table('woodworking-recipes').recipes;
    const metals=table('forging-recipes').metals;
    const pct=v=>Math.round(v*1000)/10+'%';
    const art=id=>url(data,items[id].ue_icon||items[id].icon);
    const material=(id,qty,name)=>'<div class="material"><img src="'+art(id)+'"><span>'+name+'</span><b>×'+qty+'</b></div>';
    const tier=(name,bonus)=>'<span>'+name+'<b>+'+pct(bonus)+'</b></span>';
    function spread(page,i){
        const item=items[page.id],def=item.defense;
        const r=recipes.find(v=>v.output.item===page.id);
        const plan=items['craft_plan_'+r.id];
        if(plan.craft_output!==page.id)throw Error('Unbound shield '+page.id);
        const wood=r.inputs.find(v=>v.item==='wood');
        const left='<section class="leaf intro"><div class="lead"><div class="eyebrow">卷一　·　近战武器</div>'+
            '<h1>'+item.name+'</h1><div class="submeta">盾牌　·　图稿 '+pad(i+1)+'</div></div>'+
            deco.separator()+'<div class="drawing">'+seal()+'<img src="'+art(page.id)+'"></div>'+
            '<div class="blurb"><h3>'+rune+'基础介绍</h3><p>'+page.intro+'</p></div>'+footer('盾牌',5+i*2,true)+'</section>';
        const bill='<div class="bill"><h3>制作用料<small>金属锭须选同一种</small></h3><div class="bill-grid">'+
            material(wood.item,wood.count,items[wood.item].name)+material(metals[0].item,r.metal_count,'金属锭')+
            material(r.leather_tiers[0],r.leather_count,'皮革')+'</div></div>';
        const top=Math.max(...metals.map(m=>m.damage_bonus));
        const quality=heading('材质保底','金属与皮革相加')+
            '<div class="quality">'+metals.map(m=>tier(items[m.item].name,m.damage_bonus*r.metal_share)).join('')+'</div>'+
            '<div class="quality hides">'+r.leather_tiers.map((id,j)=>tier(items[id].name,top*(1-r.metal_share)*j/(r.leather_tiers.length-1))).join('')+'</div>'+
            '<p class="qualityHint">保底最高 +'+pct(top)+'　·　加工最高 +15%　·　合计最高 +25%</p>';
        const curve=(base,step,growth)=>base+' ＋ '+(step===1?'':step+' × ')+'L ＋ '+growth+' × L(L−1) ÷ 2';
        const defense=heading('基本属性','L 为强化等级')+
            '<div class="formula"><div class="value"><b>物防</b>'+curve(def.base,def.perEnhance,def.enhanceCurve)+'</div>'+
            '<div class="value"><b>魔防</b>'+curve(def.magicBase,def.magicPerEnhance,def.magicEnhanceCurve)+'</div>'+
            '<div class="rounding">先向下取整，计入工艺加成后再向下取整</div></div>';
        const traits=heading('特性','副手')+'<section class="trait"><strong>轻巧格挡</strong><p>格挡体力消耗 −'+
            pct(1-item.shield.guardStaminaMultiplier)+'　·　弹反判定窗口 +'+pct(item.shield.parryWindowMultiplier-1)+'</p></section>';
        const right='<section class="leaf right spec">'+title(item.name)+pair('装备类型',item.weaponTypeTag,'制作地点',plan.craft_station)+
            bill+quality+defense+traits+footer('属性与特性',6+i*2,false)+'</section>';
        return '<main class="spread rifle buckler" id="s'+i+'">'+deco.engraving()+left+right+'</main>';
    }
    return {spread};
};
