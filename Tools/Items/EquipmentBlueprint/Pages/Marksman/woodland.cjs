// Hand-drawn field notebook border. The diagram fits the same 672 x 600 illustration box.
module.exports=deco=>{
    let s='<svg class="axes" viewBox="-336 -300 672 600" fill="none" stroke="#95622d" stroke-width="1.45">';
    s+='<circle r="230"/><circle r="222" stroke-dasharray="6 6"/><circle r="178" stroke="var(--accent)"/>';
    s+='<path d="M0 -263V263M-288 0H288M-174 -174L174 174M174 -174L-174 174" stroke-dasharray="16 6 2 6" stroke-width="1"/>';
    for(let i=0;i<96;i++)s+='<path transform="rotate('+i*3.75+')" d="M0 -230v'+(i%8?5:17)+'"/>';
    for(const dir of [-1,1]){
        s+='<g transform="scale('+dir+',1)" stroke="var(--accent)">';
        s+='<path d="M-16 260Q190 241 252 72Q293 -46 201 -196" stroke-width="2.6"/>';
        for(let i=0;i<16;i++){
            let a=(-.78+i*.137),x=260*Math.cos(a),y=258*Math.sin(a);
            let len= (i<3?33:46)+7*Math.sin(i*.88);
            s+='<g transform="translate('+x+','+y+') rotate('+(a*180/Math.PI+22)+') scale('+(len/50)+')">'+
                '<path fill="#728455" fill-opacity=".23" d="M0 0Q-9 -26 12 -51Q21 -21 0 0Z"/>'+
                '<path d="M0 4L12 -51M4 -14L13 -22M6 -23L1 -32" stroke-width="1.2"/></g>';
        }
        s+='<path d="M140 -205Q181 -187 209 -172 M112 -214Q186 -193 218 -152" stroke="#986027"/>';
        for(const [x,y] of [[-3,256],[180,-165],[227,107],[195,139]])s+=deco.star(x,y,13);
        s+='</g>';
    }
    return s+deco.star(0,-232,28)+deco.star(0,231,21)+'</svg>';
};
