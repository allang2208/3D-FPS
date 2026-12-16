// Chased plate outline and a linked hem for the heavy armour plates.
module.exports=deco=>{
    const cut='M0 -270 Q90 -205 242 -224 L239 -48 Q232 148 0 271 Q-232 148 -239 -48 L-242 -224 Q-90 -205 0 -270Z';
    let s='<svg class="axes" viewBox="-336 -300 672 600" stroke="#8e5d27" stroke-width="1.7" fill="none">';
    s+='<path d="'+cut+'" stroke="var(--accent)" stroke-width="2.4"/>';
    for(const k of [.975,.896,.878])s+='<path transform="scale('+k+')" d="'+cut+'"/>';
    s+='<path d="M0 -290V289 M-312 -37H312 M-266 -246L210 185 M266 -246L-210 185" stroke-width="1" stroke-dasharray="19 6 2 6"/>';
    s+='<circle cy="-37" r="158" stroke-dasharray="4 6"/><circle cy="-37" r="167"/>';
    for(const dir of [-1,1]){
        s+='<g transform="scale('+dir+',1)"><path d="M194 -256 L259 -256 L284 -231 L284 -130 M154 -265 H261 L293 -233 V-164 M279 66L222 137L158 197" stroke-width="2"/>';
        for(let j=0;j<13;j++){
            const a=Math.max(0,(j-4)/9);
            const x=.935*(239-14*a-225*a*a),y=j<4?-188+36*j:.935*(-48+392*a-73*a*a);
            s+='<ellipse cx="'+x+'" cy="'+y+'" rx="6.3" ry="8.6" transform="rotate('+(45*a)+' '+x+' '+y+')" fill="#ecd6ab"/>';
        }
        for(let j=0;j<10;j++)s+='<ellipse cx="273" cy="'+(-120+17*j)+'" rx="'+(j%2?4:10)+'" ry="14" stroke="var(--accent)" stroke-width="1.5"/>';
        for(const [x,y] of [[240,-221],[285,-37],[158,197],[229,137]])s+=deco.star(x,y,19);
        s+='</g>';
    }
    return s+deco.star(0,-267,25)+deco.star(0,265,22)+'</svg>';
};
