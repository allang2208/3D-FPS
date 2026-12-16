/* Game UI geometry. The ruling and engraved corner plates do not live in the paper scan. */
const navy='#203e49', gold='#986126', pale='#c7974e', wash='#f7e3b9';
function star(cx,cy,r) {
    let rays='';
    for(let i=0;i<8;i++) {
        const len=i%2?r*.68:r;
        rays+='<g transform="rotate('+45*i+')"><path d="M0 0 L0 -'+len+' L'+(r*.142)+' '+(-r*.31)+' Z" fill="'+gold+'"/>'+
            '<path d="M0 0 L0 -'+len+' L'+(-r*.142)+' '+(-r*.31)+' Z" fill="'+pale+'"/></g>';
    }
    return '<g transform="translate('+cx+' '+cy+')">'+rays+'<circle r="'+r*.105+'" fill="'+navy+'"/></g>';
}
function rosette(x,y,d,ink=navy) {
    let teeth='',ticks='';
    for(let i=0;i<16;i++)
        teeth+='<path d="M-5 -40 L-4 -47 L4 -47 L5 -40Z" transform="rotate('+22.5*i+')" fill="'+ink+'"/>';
    for(let i=0;i<64;i++)
        ticks+='<path d="M0 -52 V-'+(i%4?55:59)+'" stroke-width="'+(i%4?1:2)+'" transform="rotate('+5.625*i+')" stroke="'+gold+'"/>';
    return '<g transform="translate('+x+' '+y+') scale('+d/120+')">'+
        '<circle r="60" stroke="'+gold+'" fill="none" stroke-width="1.2"/>'+ticks+teeth+
        '<circle r="38" stroke="'+ink+'" fill="none" stroke-width="7"/><circle r="31.5" stroke="'+gold+'" fill="none" stroke-width="1.4"/>'+
        star(0,0,29)+'</g>';
}
function engraving(){
    const corner='<g fill="none" stroke-linecap="square">'+
        '<path d="M 61 231 V 61 H 232 M 74 203 V 74 H 203" stroke="'+gold+'" stroke-width="2"/>'+
        '<path d="M 60 267 L 53 239 V 91 L91 53 H239 L267 60 M 86 198 V 172 A86 86 0 0 0 172 86 H 198" stroke="'+navy+'" stroke-width="3"/>'+
        '<path d="M106 218 V191 A87 87 0 0 0 191 106 H218 M 101 200 V184 A87 87 0 0 0 184 101 H 200" stroke="'+gold+'" stroke-width="1.6"/>'+
        '<path d="M 74 212 l7 12 -7 12 -7 -12Z M 212 74 l12 -7 12 7 -12 7Z" stroke="'+gold+'" fill="'+pale+'"/>'+
        '<path d="M61 176 H39 M176 61 V39 M132 132 L173 173 M154 173 L173 173 173 154" stroke="'+navy+'" stroke-width="1.65"/>'+
        '<circle cx="175" cy="175" r="4" stroke="'+gold+'" stroke-width="3"/>'+
        '<circle cx="99" cy="99" r="59" fill="'+wash+'" stroke="none"/>'+rosette(99,99,114)+'</g>';
    let panel='<g fill="none" stroke="'+gold+'" stroke-width="1.7">'+
        '<path d="M 120 63 H 904 M120 1473 H904 M63 120 V1416 M961 120 V1416"/>'+
        '<path d="M 147 92 H877 M147 1444 H877 M92 147 V1389 M932 147 V1389" stroke-width="1.1"/>'+
        '<path d="M192 106 H832 M192 1430 H832 M106 192 V1344 M918 192 V1344" stroke="'+navy+'" stroke-width="2.5"/></g>';
    let scale='';
    for(let j=0;j<=36;j++){
        const t=300+11.78*j, length=j%6===0?13:j%3===0?8:4;
        scale+='M'+t+' 64v'+length+' M'+(1024-t)+' 1472v-'+length;
    }
    panel+='<path d="'+scale+'" stroke="'+gold+'" stroke-width="1.2"/>';
    for (const [tx,ty,r] of [[0,0,0],[1024,0,90],[1024,1536,180],[0,1536,270]]) {
        panel+='<g transform="translate('+tx+' '+ty+') rotate('+r+')">'+corner+'</g>';
    }
    for(const y of [77,1459]) panel+='<path d="M459 '+y+' h106" stroke="'+navy+'" stroke-width="2"/><circle cx="512" cy="'+y+'" r="22" fill="'+wash+'" stroke="'+gold+'" stroke-width="1.3"/>'+star(512,y,22);
    for(const x of [86,938]) {
        panel+='<g transform="translate('+x+' 768)" stroke="'+gold+'" fill="none">'+
            '<path d="M0 -122 V122 M-6 -62 L 0 -89 6 -62 M-6 62 L0 89 6 62"/>'+
            '<path d="M0 -28L10 0 0 28 -10 0Z" stroke-width="2" fill="'+wash+'"/>'+
            '<circle r="4" fill="'+navy+'"/></g>';
    }
    return '<svg class="frame" width="2048" height="1536" viewBox="0 0 2048 1536"><defs><g id="framePlate">'+
        panel+'</g></defs><use href="#framePlate"/><use href="#framePlate" x="1024"/></svg>';
}
function compass() {
    return '<svg viewBox="0 0 132 132" fill="none"><g stroke="'+gold+'">'+
     '<circle cx="66" cy="66" r="51" stroke-dasharray="3 5" stroke-width="2"/><circle cx="66" cy="66" r="43"/>'+
     '<path d="M1 66H131M66 0V131M16 16L116 116M16 116L116 16M11 86Q66 114 121 86"/></g>'+
     '<g stroke="'+navy+'" stroke-width="2.5" stroke-linejoin="round"><path d="M60 33L22 116 35 105 68 38 M72 33L110 116 97 105 64 38" fill="'+navy+'"/>'+
     '<path d="M59 16H73V28H59Z" fill="'+gold+'"/><circle cx="66" cy="33" r="11" fill="'+pale+'"/><circle cx="66" cy="33" r="4"/>'+
     '<path d="M28 77H104 M28 72V82 M104 72V82" stroke-width="4"/></g></svg>';
}
function separator() {
    return '<svg class="fillet" viewBox="0 0 672 20"><path d="M0 7 H310 M362 7 H672 M0 13H310 M362 13H672" stroke="'+gold+'" stroke-width="1.5"/>'+
       '<path d="M306 10 L316 6 326 10 316 14Z M366 10 L356 6 346 10 356 14Z" fill="'+navy+'"/>'+star(336,10,11)+'</svg>';
}
module.exports={star,rosette,engraving,compass,separator};
