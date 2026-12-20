"""Reuse the original four sheet layouts. Only the plaque and its detail sheet change."""
from pathlib import Path
layout_src=Path(__file__).with_name('plates.py')
stock=layout_src.read_text(encoding='utf-8-sig').rsplit('run(layout)',1)[0]
exec(compile(stock,str(layout_src),'exec'))
def placard():
    h=put('<span class="strike"></span><em>FPSGAME</em><b>/</b>赐福镭射 · 夹座铭牌',70,33,'bar')
    h+=put('BL-01 &nbsp; / &nbsp; NAMEPLATE',880,35,'barR')
    h+=put('',70,84,'rule')
    for ix,x,frame_name,txt,sub in [('A',70,'plate_ui','游戏 UI 字体','Noto Sans SC Bold'),('B',820,'plate_stencil','切角工业字','定制字形')]:
        h+=f'<div style="position:absolute;top:125px;left:{x}px;width:710px;height:288px;overflow:hidden;background:#7f8689">{img(frame_name,0,0,710)}</div>'
        h+=put(f'<b style="color:#a57331;font:700 30px Bahnschrift">{ix}</b>&ensp;{txt}',x,446,'caption','font-size:25px;')
        h+=put(sub,x+706,454,'sub','transform:translateX(-100%);white-space:nowrap;letter-spacing:.7px')
    return h
def go():
    if mode=='publish':
        layout()
        draw(hero().replace((work/'hero.png').as_uri(),(work/'hero_stencil.png').as_uri()),'BL01_B_Industrial',1600,1100,2,'night')
        for name in ['plate_ui','plate_stencil','hero_stencil']:
            shutil.copyfile(work/(name+'.png'),review/'Views'/(name+'.png'))
    draw(placard(),'BL01_Nameplate_AB',1600,530,2 if mode=='publish' else .9,'paper')
run(go)
