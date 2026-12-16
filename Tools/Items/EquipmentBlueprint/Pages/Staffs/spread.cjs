// The staff carries two distinct formulas. Woodworking modifies only the magic contribution.
module.exports=function staffs(api){
    const {items,table,url,data,seal,deco,pad,heading,title,footer,pair,rune}=api;
    const recipes=table('woodworking-recipes').recipes;
    const catalog=table('staffs');
    const cores=table('wood-cores');
    const growth=(base,per)=>base+' ＋ '+(per===1?'':per+' × ')+'L';
    function stats(item){
        const m=item.matkFormula,p=item.attackFormula;
        const magic=m.intMul===m.wisMul&&m.enhanceIntMul===m.enhanceWisMul?
            '＋（智力＋精神）×（'+growth(m.intMul,m.enhanceIntMul)+'）':
            '＋ 智力 ×（'+growth(m.intMul,m.enhanceIntMul)+'）<br>＋ 精神 ×（'+growth(m.wisMul,m.enhanceWisMul)+'）';
        const labels={str:'力量',dex:'敏捷'};
        const physical=p.attrs.map(a=>'＋ '+labels[a.key]+' ×（'+growth(a.base,a.perEnhance)+'）').join('<br>');
        const row=(label,first,rest)=>'<div class="stat"><b>'+label+'</b><div>'+first+'<br>'+rest+'</div></div>';
        return heading('基本属性','L 为强化等级')+
          '<div class="formula">'+row('魔法攻击',growth(m.base,m.enhanceBase),magic)+
          row('物理攻击',growth(p.base,p.enhanceFlat),physical)+
            '<div class="rounding">魔攻先四舍五入，计入工艺加成后再四舍五入</div></div>';
    }
    function spread(page,i){
        const item=catalog[page.id],r=recipes.find(v=>v.output.item===page.id);
        const plan=items['craft_plan_'+r.id];
        if(plan.craft_output!==page.id)throw Error('Unbound staff '+page.id);
        const left='<section class="leaf intro"><div class="lead"><div class="eyebrow">卷三　·　魔法武器</div>'+
            '<h1>'+item.name+'</h1><div class="submeta">法杖　·　图稿 '+pad(i+1)+'</div></div>'+
            deco.separator()+'<div class="drawing">'+seal()+'<img src="'+url(data,item.ue_icon)+'"></div>'+
            '<div class="blurb"><h3>'+rune+'基础介绍</h3><p>'+page.intro+'</p></div>'+footer('法杖',5+2*i,true)+'</section>';
        const cell=(id,name,n)=>'<div class="material"><img src="'+url(data,items[id].ue_icon)+'"><span>'+name+'</span><b>× '+n+'</b></div>';
        const wood=r.inputs.find(v=>v.item==='wood');
        const bill='<div class="bill"><h3>制作用料<small>木芯任选一种</small></h3><div class="bill-grid">'+
            cell(wood.item,items[wood.item].name,wood.count)+cell(cores.cores[0].item,'木芯',cores.core_count)+'</div></div>';
        const ladder=heading('木芯保底','加工另加 0～15%')+'<div class="tiers">'+cores.cores.map(c=>
            '<span>'+c.name+'<b>+'+Math.round(c.damage_bonus*100)+'%</b></span>').join('')+
            '</div><div class="limit">木芯与加工加成相加，魔攻最高 +25%</div>';
        const traits=heading('特性','主手')+'<section class="trait"><strong>晶辉照明</strong>'+
            '<p>按 G 开关杖头光源。照明无消耗、无冷却，收起长杖时熄灭。</p></section>';
        const right='<section class="leaf right spec">'+title(item.name)+pair('装备类型','法杖','制作地点',plan.craft_station)+
            bill+ladder+stats(item)+traits+footer('属性与特性',6+2*i,false)+'</section>';
        return '<main class="spread rifle staff" id="s'+i+'">'+deco.engraving()+left+right+'</main>';
    }
    return {spread};
};
