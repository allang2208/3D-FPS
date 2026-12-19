"""Cue times are on a 60 Hz timeline. R/L refer to the equipped character, not asset indices."""
from rig import *
cost=1.33
def reload_len(gun,empty):
    # Original one-handed phase markers, scaled once by this weapon's handling and dual cost.
    return round(cost*({'N':(142,178),'D':(130,136)}[gun][int(empty)]))
def take(name,guns,end,events,labels):
    return dict(name=name,guns=guns,end=end,events=events,labels=labels)
scenes=[
 take('Crossfire','ND',1044,[
  (0,'r','equip'),(7,'l','equip'),
  (100,'r','fire'),(127,'r','fire'),(177,'l','fire'),(229,'l','fire'),
  (279,'r','fire'),(296,'l','fire'),(316,'r','fire'),(333,'l','fire'),(351,'r','fire'),(367,'l','fire'),(385,'r','fire'),
  (438,'r','reload'),(489,'l','fire'),(539,'l','fire'),(581,'l','reload'),
  (654,'r','fire'),(686,'r','fire'),(722,'r','fire'),
  (786,'r','fire'),(786,'l','fire'),(835,'l','last'),(851,'r','last'),
  (968,'l','holster'),(978,'r','holster')],
  [(0,'错时拔枪','DRAW'),(57,'双枪待机','READY'),(93,'右手点射','RIGHT'),(162,'左手点射','LEFT'),(263,'左右交替','ALTERNATE'),
   (426,'右手换弹 · 左手掩护','RIGHT RELOAD'),(572,'左手换弹 · 右手掩护','LEFT RELOAD'),(764,'双枪齐射','PAIRED'),(822,'末发 · 分别后锁','LOCK BACK'),(953,'空仓收枪','HOLSTER')]),
 take('Recovery','DN',884,[
  (0,'l','draw_empty'),(6,'r','draw_empty'),(86,'r','reload_empty'),(231,'l','reload_empty'),
  (314,'r','fire'),(368,'r','fire'),(495,'l','fire'),(511,'r','fire'),(545,'l','last'),
  (589,'l','reload_empty'),(641,'r','fire'),(713,'r','fire'),(772,'r','fire'),
  (822,'r','holster'),(830,'l','holster')],
  [(0,'空仓拔枪 · 交换左右手','SWAPPED'),(68,'右手空仓换弹','RIGHT EMPTY'),(220,'左手接替换弹','LEFT EMPTY'),
   (302,'右手恢复射击','COVER'),(476,'交替射击 · 左枪后锁','ONE LOCKED'),(579,'单侧空仓 · 另一侧继续射击','INDEPENDENT'),(812,'交错收枪','HOLSTER')]),
 take('Traverse','NN',706,[
  (0,'r','equip'),(6,'l','equip'),(68,'b','walk',100),(153,'b','sprint',131),(293,'l','fire'),(306,'r','fire'),
  (345,'r','strike'),(426,'l','strike'),(512,'r','last'),(529,'l','last'),(554,'b','sprint',84),
  (651,'l','holster'),(655,'r','holster')],
  [(0,'同型双持 · 夜鹰','N9 PAIR'),(66,'移动 · 抬枪冲刺','SPRINT'),(264,'急停回握 · 左右点射','RECOVER'),(334,'右侧近战 · 左臂避让','RIGHT STRIKE'),
   (414,'左侧近战 · 右臂避让','LEFT STRIKE'),(499,'空仓冲刺与收枪','EMPTY SPRINT')]),
 take('Mass','DD',835,[
  (0,'l','equip'),(5,'r','equip'),(69,'r','inspect'),(204,'l','inspect'),(371,'r','fire'),(394,'l','fire'),(423,'r','fire'),(448,'l','fire'),
  (505,'l','last'),(537,'r','last'),(574,'r','strike'),(663,'l','strike'),
  (771,'l','holster'),(780,'r','holster')],
  [(0,'同型双持 · 沙漠之鹰','DE PAIR'),(63,'依次检视 · 另一侧让位','INSPECT'),(352,'重型双枪 · 交替射击','ALTERNATE'),(491,'末发后锁','LOCK BACK'),(562,'空仓近战 · 交叉避让','EMPTY STRIKE'),(757,'收枪','HOLSTER')])
]
def events(c,side,filters):
    for row in c['events']:
        if row[1] in (side,'b') and row[2] in filters:yield row

# Lead with two mixed-hand studies, then retain the original four 60 Hz takes.
def mixed(key,guns,first):
    off='l' if first=='r' else 'r'
    return take(key,guns,408,[(0,'r','equip'),(7,'l','equip'),(68,first,'strike'),(129,off,'strike'),
        (187,first,'last'),(211,off,'last'),(242,first,'strike'),(298,off,'strike'),(355,first,'holster'),(363,off,'holster')],
        [(0,'交替出手 · 拔枪','DRAW'),(63,'第一次横挥 · 转枪回握','SWEEP   /   01'),(124,'换手横挥 · 转枪回握','SWEEP   /   02'),
        (181,'回握后点射 · 双枪后锁','LAST ROUND'),(236,'空仓转枪 · 保持后锁','LOCKED   /   01'),(292,'空仓接替 · 另一手避让','LOCKED   /   02'),(351,'收枪','HOLSTER')])
scenes=[mixed('NightjarRight','ND','r'),mixed('NightjarLeft','DN','l')]+scenes
