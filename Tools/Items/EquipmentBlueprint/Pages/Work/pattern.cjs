// Workwear plates: dressmaker's chalk, stitched cloth edges, buttons and a measuring tape.
module.exports=deco=>{
    let s='<svg class="axes" viewBox="-336 -300 672 600" stroke="#805626" stroke-width="1.55" fill="none">';
    s+='<path d="M-280 0H280M0 -260V260" stroke-dasharray="20 7 3 7"/>';
    s+='<circle r="206" stroke-dasharray="1 6"/><circle r="240"/><circle r="230" stroke-width="2.3" stroke="var(--accent)" stroke-dasharray="9 8"/>';
    for(const side of [-1,1]){
        s+='<g transform="scale('+side+',1)"><path d="M66 -207H181Q269 -207 269 -119V119Q269 207 181 207H66"/>';
        s+='<path d="M72 -197H181Q259 -197 259 -119V119Q259 197 181 197H72" stroke="var(--accent)" stroke-dasharray="7 6"/>';
        s+='<path d="M286 -155V155 M306 -155V155" stroke-width="1.35"/>';
        for(let i=0;i<=40;i++)s+='<path d="M286 '+((i-20)*7.5)+'h'+(i%5?6:i%10?12:20)+'"/>';
        for(let dir of [-1,1]){
            s+='<g transform="translate(208,'+(197*dir)+') rotate(35)"><circle r="20" fill="#ead4a4"/><circle r="16"/>';
            for(let x of [-5,5])for(let y of [-5,5])s+='<circle cx="'+x+'" cy="'+y+'" r="2.5" fill="#805626"/>';
            s+='<path d="M-5 -5L5 5M-5 5L5 -5" stroke-width="2.6" stroke="var(--accent)"/></g>';
            s+='<path d="M110 '+(244*dir)+'h43l10 '+(-8*dir)+' 10 '+(8*dir)+'h24" stroke="var(--accent)"/>';
        }
        s+='</g>';
    }
    return s+deco.star(0,-237,22)+deco.star(0,237,22)+'</svg>';
};
