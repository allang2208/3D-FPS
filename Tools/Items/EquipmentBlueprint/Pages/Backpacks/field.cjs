// Map contours and a measured bearing behind each pack. Drawn at plate resolution.
const deco=require('../Engraved/ornaments.cjs');
function survey(index,ink){
    const n=x=>x.toFixed(1);
    let map='';
    for(let i=0;i<19;i++){
        let line='';
        for(let j=0;j<=126;j++){
            const a=j*Math.PI/63, r=85+i*18+14*Math.sin(a*4+index)+19*Math.sin(a*3+index/3)+9*Math.cos(a*7-i/7);
            line+=(j?'L':'M')+n(345+Math.cos(a)*r)+' '+n(290+.78*Math.sin(a)*r);
        }
        map+='<path stroke-width="'+(i%4?1:2.5)+'" d="'+line+'Z"/>';
    }
    let dial='';
    for(let j=0;j<72;j++)
        dial+='<path transform="rotate('+5*j+')" d="M0 -249v'+(j%3?7:j%9?14:22)+'" stroke-width="'+(j%3?1.1:2.2)+'"/>';
    return '<svg class="contours" viewBox="0 0 672 552" fill="none">'+
        '<defs><radialGradient id="fade'+index+'"><stop offset=".06" stop-color="black"/><stop offset=".68" stop-color="white"/><stop offset="1" stop-color="black"/></radialGradient>'+
        '<mask id="map'+index+'"><ellipse cx="336" cy="276" rx="336" ry="276" fill="url(#fade'+index+')"/></mask></defs>'+
        '<g mask="url(#map'+index+')" stroke="'+ink+'" opacity=".37">'+map+'</g>'+
        '<path d="M34 411 Q94 337 73 268 T131 150 Q176 107 308 150 T536 130 T628 122" stroke="#94351f" stroke-width="2.8" stroke-dasharray="9 8" opacity=".83"/>'+
        '<g stroke="#9c622d" opacity=".8"><circle cx="34" cy="411" r="7" stroke-width="3"/><circle cx="628" cy="122" r="7" stroke-width="3"/>'+
        '<g transform="translate(336 275)"><circle r="250" stroke-width="1.8"/><circle r="253"/><circle r="221" stroke-dasharray="3 6"/>'+dial+
        '<path d="M-288 0H288M0 -267V267" stroke-dasharray="14 4 3 4"/></g></g>'+
        '<g transform="translate(60 79)"><circle r="33" stroke="'+ink+'" stroke-width="1.8"/><circle r="41" stroke="#9f6932" stroke-dasharray="2 3"/>'+
        '<path d="M0 -52 L11 0 L0 43 L-11 0Z" fill="'+ink+'"/><path d="M0 -52 L0 43 L-11 0Z" fill="#a77736"/>'+deco.star(0,0,23)+'</g>'+
        '<g transform="translate(520 470)" opacity=".88" stroke="'+ink+'" stroke-width="2.6" stroke-linejoin="round"><path d="M0 15L38 -26L53 -10L88 -58L148 15H0M20 15L38 -13M35 15L53 -10M53 15L88 -42L71 15M69 -32L82 -24L88 -35L105 -20"/><path d="M11 23H137M38 31H93" stroke-width="1.6"/></g>'+
        deco.star(336,22,18)+deco.star(336,528,16)+'</svg>';
}
function stitching(ink){
    return '<svg viewBox="0 0 115 36" stroke="'+ink+'" stroke-width="2" fill="none"><path d="M0 21Q23 32 48 12T100 12 Q99 20 79 13"/><path d="M1 30L101 6Q114 2 110 9Q106 16 95 15L1 30Z"/><path d="M98 11L106 9" stroke-width="3"/></svg>';
}
function lattice(cols,rows,size,ink){
    const w=cols*size,h=rows*size;
    let d='';
    for(let j=1;j<cols;j++)d+='M'+(j*size)+' 0v'+h;
    for(let j=1;j<rows;j++)d+='M0 '+(j*size)+'h'+w;
    return '<svg width="'+(w+8)+'" height="'+(h+8)+'" viewBox="-4 -4 '+(w+8)+' '+(h+8)+'" stroke="'+ink+'">'+
        '<rect width="'+w+'" height="'+h+'" stroke-width="2.8" fill="'+ink+'" fill-opacity=".12"/>'+
        '<path d="'+d+'" fill="none" stroke-width="1.45"/></svg>';
}
module.exports={survey,stitching,lattice};
