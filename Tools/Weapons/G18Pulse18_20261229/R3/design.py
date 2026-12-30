"""P18 R3. Replacement for the game model's 05_Irons collection only."""
from paths import TOOL,WORK
import sys
sys.path.insert(0,str(TOOL.parent))
from R2.design import *
# Material atlas swatches are independent of the OLED, the pod light and the backplate.
FINISH={
    'SightCyan':('00455c',.52,1,0,'0095b0'),
    'RearGuide':('384b51',.71,0,0,'163039'),
    'SightMatte':('24282e',.68,0,1,'000000'),
    'SightLip':('424953',.45,1,1,'000000'),
    'LightTrap':('0b1014',.82,0,0,'000000'),
    'CyanCore':('006975',.55,1,0,'00c3d6')}
MAT.update({k:v[:4] for k,v in FINISH.items()})
PARTS[:]=[p for p in PARTS if p['group']!='05_Irons']
start=len(PARTS)
group('05_Irons',SLIDE)
Y=102.0
front_radius=7.55
rear_radius=2.05
# In the camera's projected view the front crest and shoulders share a height.
# Use a flat observer-facing front post, a dark optical surround and a clear circular cap.
part('Front post',soft(P(362,121,377,94,382,89.4,401,89.4,404,92,404,116,408,121),1.12),
     -10.65,10.65,'SightMatte',1.02)
part('Blade anti glare face',soft(P(-10.6,118,-10.6,92,-8.7,89.4,8.7,89.4,10.6,92,10.6,118),.84),
      402,404.7,'SightMatte',.53,'end')
part('Front dark surround',C(0,Y,9.51,64)-C(0,Y,7.39,64),404.1,405.94,'LightTrap',.38,'end')
part('Front light pipe',C(0,Y,front_radius,72),404.5,406.18,'SightCyan',.26,'end')
part('Cyan centre',C(0,Y,4.85,56),406.08,406.30,'CyanCore',.065,'end')
part('Post foot',soft(P(362,121,366,116,406,116,410,121),.85),-12,12,'SightMatte',.7)
# Quiet, non-reflecting shoulders. Leave a dark strip of air on either side of the post.
notch=soft(P(-43,126,-43,105,-34.5,93.3,-13.2,93.3,-13.2,114.8,13.2,114.8,
              13.2,93.3,34.5,93.3,43,105,43,126),1.12)
part('Rear notch',notch,1013,1053,'SightMatte',1.04,'end')
for s in (-1,1):
    x=s*26
    part('Guide socket',C(x,Y,3.7,36)-C(x,Y,1.91,36),1052.4,1053.7,'LightTrap',.28,'end')
    part('Rear dot',C(x,Y,rear_radius,36),1052.7,1053.81,'RearGuide',.16,'end')
pair('Rear shoulder',soft(P(1008,125,1017,103,1045,103,1053,125,1038,125,1041,133,1013,133,1017,125),.95),
    35.5,43.3,'SightMatte',.78)
pair('Rear edge',soft(P(1017,106,1020,99,1043,99,1046,106),.6),35.4,39.2,'SightLip',.48,2)
IRON=PARTS[start:]
if __name__=='__main__':
    WORK.mkdir(parents=True,exist_ok=True)
    (WORK/'irons.json').write_text(json.dumps(dict(parts=IRON,finishes=FINISH,center=Y,
        front_radius=front_radius,rear_radius=rear_radius,first_index=start),indent=None))
    print('R3 assembly:',len(PARTS),'solids /',len(IRON),'iron-sight components')
