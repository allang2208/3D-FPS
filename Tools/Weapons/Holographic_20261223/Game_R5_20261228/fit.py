"""Group only identical external seats. Dimensions are local art units in the HX10 model."""
from survey import *
m=json.loads((work/'Input_assembly.json').read_text(encoding='utf8'))
plans={};assigned=set()
def group(key,defs,front,depth,roof,note,**extra):
    tokens=[k for k in cases if k in defs.split() or k.split('__')[0] in defs.split()]
    assert tokens and not assigned.intersection(tokens)
    assigned.update(tokens)
    keys=set(m[k]['mesh'] for k in tokens)
    assert len(keys)==1
    src=keys.pop()
    name=src+'_R5'+('_'+key if key else '')
    side=extra.pop('side',16.2)
    covers=[]
    if depth>1 and not extra.get('clear',False):
        inside=extra.pop('inside',12.5)
        covers=[[front+1.85,46.7,depth-.3,inside,16.75]]
    plans[name]=dict(source=src,cases=tokens,front=front,skirt=depth,seat=roof,wall=side,
                     notes=note,covers=covers,**extra)
group('','725 svch svd qbz191__0',-65,4.15,0,'标准长轨，连续侧裙；725 沿开合桥座装配')
group('Ridge','akm__1',-65,3.25,.107,'红脊直轨，不叠原厂侧桥')
group('M4','m4a1__0 m4a1__1',-65,3.25,3.46,'原厂及霜穹秘仪，内侧抬高让出轨冠',inside=14)
group('Energy','m4a1__2',-65,2.55,11.64,'能量加速高轨，深内腔避让两侧鼓包',side=19.45,clear=True)
group('QBZ','qbz191__1 qbz191__2',-65,3.78,.215,'碳纤维螺旋过热与散热鳞甲枪机，避开加强筋',inside=14.8)
group('A762','a762',-65,5.55,0,'深齿导轨，包边加深')
group('M249','m249',-51,2.7,1.83,'短轨前收，避让供弹盖前缘',span=[-33.2,46])
group('PKM','pkm_lowpoly',-58,5.15,0,'前端收至供弹盖轨内')
group('LMG','lmg201',-55.5,6.43,0,'避开活动盖，后缘下方单独避让照门',inside=15.3,heel=[41.75,5.55])
group('M24','m24',-62,2.36,1.93,'普通与进阶枪机共用高轨内腔',inside=15.4)
group('S90','super90',-49,2.94,-.315,'短上轨，底面补偿原有悬空',span=[-46.5,46])
group('Short','m870 saiga12k',-51,5.12,1.95,'覆盖转接条下层齿缝，保留原桥脚与下方空间',span=[-31,46])
group('','akm__0 akm__2',-60,2.78,0,'原厂和黑隼使用原燕尾桥上台面',clear=True)
group('','hk416',-51.8,3.75,0,'保留斜轨角度，避开液压型前方开口')
group('','m16a2__0',-59,4.05,0,'提把槽采用封闭斜桥，避让两边上缘',clear=True,
      skip_adapter=True,carry=True,span=[-55.5,45.25])
group('Dawn','m16a2__1',-59,4.05,0,'晨曦裁决独立槽深，封闭斜桥收口',clear=True,
      skip_adapter=True,carry=True,span=[-55.5,45.25],channel_depth=20.30)
group('Astral','m16a2__2',-64,6.55,-4.72,'星陨仪轨独立直装顶轨，移除提把桥与穿出螺帽',skip_adapter=True)
group('','ash12__0 ash12__1',-56,6.1,0,'短前台避开前瞄柱，两侧避让原座',clear=True)
group('Rose','ash12__2',-60,2.15,4.33,'蔷薇线高轨直座，不重复叠加原厂鞋座',skip_adapter=True,clear=True)
group('','m1911',-51.5,1.75,0,'套筒座收窄，后端留出照门空间',heel=[36,.71],clear=True,
      skip_adapter=True,span=[-45,40],foot=[-47,43,12.15,19.3,19.98])
group('','dan_wesson715',-49,2.65,0,'按转轮上桥的中心脊重做承托面',clear=True,skip_adapter=True,foot=[-48.55,48,7.8,15.,18.6])
group('','g18',-51.5,3.1,0,'套筒鞍座，前后内收；照门上方保持间隙',span=[-46,34],clear=True,
      skip_adapter=True,foot=[-48.75,37,13.22,18.75,19.9])
group('','pit_viper2011',-52,2.6,0,'避让套筒两侧和原照门，后部收口',span=[-45,32],heel=[19,2.38],clear=True,
      side=17.65,skip_adapter=True,foot=[-48,34,9.95,17.8,19.7])
group('','desert_eagle',-52.5,4.52,0,'固定枪管轨，前部避开台肩、后部避开枪身',side=17.9,clear=True,heel=[31,.72],toe=[-45,2.05])
assert set(cases)==assigned
surface=np.load(work/'Input_surface.npz')
for row in plans.values():
    if 'foot' not in row:continue
    start,end,depth,inside,outside=row['foot']
    # Build the inside face from the standing slide. Keep the rear open for
    # travel and leave the visible edge continuous over the mounting footprint.
    crown=np.maximum.reduce([surface[t+'_raw'][:,abs(Y)<=inside+.12].max(1) for t in row['cases']])
    x=np.linspace(start,end,19)
    heights=[round(max(.02-depth,float(crown[(X>=p-.28)&(X<=q+.28)].max()))+.025,3) for p,q in zip(x,x[1:])]
    row['insole']=[[float(xx),max(heights[max(i-1,0):i+1])] for i,xx in enumerate(x)]
(work/'plan.json').write_text(json.dumps(plans,ensure_ascii=False,indent=2),encoding='utf8')
print(len(plans),'profiles',len(assigned),'assemblies')
