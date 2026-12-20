"""Run only on request. Actual saved PBR collection under the same Cycles studio as the RL-01."""
from pathlib import Path
import sys
codepath=Path(__file__).resolve().parents[2]/'RedLaser_20261219'/'render_model.py'
s=codepath.read_text(encoding='utf8')
s=s.replace('RL01_Master.blend','BL01_Master.blend').replace("filename='RL01_'","filename='BL01_'")
i=s.index('views={');j=s.index('for name in (arg[2:]',i)
s=s[:i]+'''views={
    '01_Front':((-.97,-1,.502),105,(-2,0,-4.8),.287,2688),
    '02_Rear':((.95,-1,.59),105,(1,0,-4.6),.29,2688),
    '03_Sun':((.29,-1,.3),39,(9.4,-13.7,-.2),.169,2460),
    '04_Lens':((-1,-.53,.23),51,(-34.5,-1,.5),.186,2520),
    '05_Controls':((-.38,-.575,1),69,(.1,-2,12.4),.199,2400),
    '06_Nameplate':((-.43,-1,.256),38,(6.1,-11.5,-22.5),.16,1880),
}
box('Warm strip',(71,-96,-8),19,50,26300,(1,.868,.712))
box('Hot bronze',(-117,-31,40),12,48,17600,(1,.88,.707))
extra={'03_Sun':[box('Medallion return',(-32,-97,-23),31,64,26930,(1,.94,.814),(11,-15,0))],
       '05_Controls':[box('Grip grazing',(-64,11,34),14,51,16400,(1,.92,.859),(8,0,17))],
       '06_Nameplate':[box('Badge',(0,-80,-8),48,25,21400,(1,.93,.86),(7,-11,-21))]}
'''+s[j:]
exec(compile(s,str(codepath),'exec'))
