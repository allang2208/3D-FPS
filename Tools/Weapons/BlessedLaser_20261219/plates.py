"""Keep the shared FPSGAME attachment review grid. Renders stay independent of board text and layout."""
from pathlib import Path
template=(Path(__file__).resolve().parent.parent/'RedLaser_20261219'/'plates.py').read_text(encoding='utf-8-sig')
exec(compile(template[:template.index('def concept():')].replace('&nbsp;03</span>','&nbsp;04</span>'),'<attachment sheet>','exec'))
graphics=template[template.index('def ortho():'):template.index('def layout():')]
graphics=graphics.replace('RL-01','BL-01').replace('红色激光指示器','赐福激光镭射').replace('bf2928','ad762d')
graphics=graphics.replace('585 140','588 140').replace('585 1032','588 1032').replace('1439','1436').replace('M 585 476','M 588 476').replace('755','759')
graphics=graphics.replace("'hero','升级概念'","'clear','升级概念'").replace('分区材质','日轮嵌金').replace('同机位、同光照。旧版用中性材质展示原网格，右侧为升级概念。','同一机位和灯光，按旧件材质分区重新着色。两款均关闭光束。')
exec(compile(graphics,'<orthographic and comparison>','exec'))
css+='''
:root{--red:#a57331;--rule:#bebab1}
.paper{background:#f6f5f0}
.sheet{background:linear-gradient(154deg,#fbfaf8,#eae8df)}
.night{background:#212529;color:#faf5eb;--red:#edbe7b;--muted:#e7ded0;--rule:#fffffe52}
.night .sub{color:#e1dcd3}
.night .rule{border-color:#faeaca55 !important}
.night .num span,.night .bar b{color:#e3cfae}
.night .strike{background:#f7f2ea;box-shadow:-13px 0 #f7f2ea,-26px 0 var(--red)}
.night .foot i{background:#ffffff63}
'''
def hero():
    h=img('hero',0,0,1600)
    h+=frame(1,1100,'BLESSED LASER &nbsp; / &nbsp; CONCEPT','<b>CMF</b><i></i>石墨黑金属外壳<i></i>香槟金嵌饰<i></i>琥珀色镀膜镜片')
    h+=put('BL<i>-</i>01',66,142,'big')
    h+=put('赐福激光镭射',71,255,'cn')
    h+=put('M4 &nbsp; / &nbsp; 嵌金日轮与金色流丝',73,320,'sub')
    return h
def detail():
    h=frame(4,1030,'BL-01 &nbsp; / &nbsp; DETAILS','<b>BL-01</b><i></i>嵌金日轮靠反射显色。光源仅位于镜组深处。')
    for a,x in [('glass',70),('jewel',820)]:
        h+=f'<div style="position:absolute;overflow:hidden;left:{x}px;top:136px;width:710px;height:443px;background:#ddd9d3">'+img(a,0,-43,710)+'</div>'
    h+=label('01','单孔镜组','OPTICS',72,605)
    h+=label('02','日轮嵌金','SOLAR INLAY',820,605)
    h+=put('BL-01',78,728,'midtitle')+put('尾键与夹座',80,807,'cn')
    h+=img('rear',932,594,488)
    h+=put('橡胶尾键带九条凸筋，两侧逐渐收短。',382,774,'sub')
    h+=put('夹座保留原件与导轨的接触面。',382,821,'sub')
    return h
def layout():
    density=2 if mode=='publish' else .82
    if mode=='publish':
        (review/'Views').mkdir(exist_ok=True,parents=True)
        for n in ['hero','clear','side','front','top','legacy','rear','jewel','glass']:
            shutil.copyfile(work/(n+'.png'),review/'Views'/(n+'.png'))
    draw(hero(),'BL01_01_Concept',1600,1100,density,'night')
    if mode=='hero':return
    draw(ortho(),'BL01_02_Orthographic',1600,1210,density,'paper')
    draw(comparison(),'BL01_03_Comparison',1600,870,density,'sheet')
    draw(detail(),'BL01_04_Details',1600,1030,density,'paper')
run(layout)
