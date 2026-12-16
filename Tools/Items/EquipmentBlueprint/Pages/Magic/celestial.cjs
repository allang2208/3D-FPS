// The illustrated star dial sits behind equipment art. All page hit regions stay unchanged.
module.exports=deco=>{
    let s='<svg class="axes" viewBox="-336 -300 672 600" stroke="#916630" stroke-width="1.35" fill="none">';
    s+='<circle r="242"/><circle r="235"/><circle r="210" stroke-dasharray="2 8"/>';
    for(const tilt of [32,-32])s+='<ellipse rx="290" ry="119" transform="rotate('+tilt+')" stroke="var(--accent)"/>';
    for(let j=0;j<144;j++)s+='<path transform="rotate('+2.5*j+')" d="M0 -235v'+(j%12?j%3?5:10:20)+'"/>';
    for(let j=0;j<8;j++)s+='<g transform="rotate('+45*j+')"><path d="M-12 -204L0 -259L12 -204L0 -183Z M0 -183V-259"/>'+deco.star(0,-235,17)+'</g>';
    for(let side of [-1,1]){
        s+='<g transform="scale('+side+',1)"><path d="M196 -172L266 -112L253 -45L297 17L255 58L277 143" stroke-width="1.65"/>';
        for(let [x,y,r] of [[196,-172,13],[266,-112,17],[253,-45,8],[297,17,13],[255,58,9],[277,143,13]]){
            s+='<circle cx="'+x+'" cy="'+y+'" r="'+(r*.78)+'" fill="#f6e6c6"/>'+deco.star(x,y,r);
        }
        s+='</g>';
    }
    return s+'</svg>';
};
