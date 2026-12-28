"""Output the existing Motion R3 shots with the revised R6 artwork."""
from paths import *
import shutil,runpy
if __name__=='__main__':
    if 'prepare' in sys.argv:
        shutil.copyfile(BASE/'Motion_R2/config.json',WORK/'config.json')
        for name in ['Timeline.json','Motion.wav','Grip.json','Foley.json','PlanB.json']:
            shutil.copyfile(MOTION/name,FINAL/name)
        for label in ('Walnut','Chase'):
            shutil.copytree(STATIC/'Textures'/label,MASTER/'Textures'/label,dirs_exist_ok=True)
        shutil.copyfile(STATIC/'Rig.json',MASTER/'Rig.json')
        return_page=MOTION.parents[4]/'ArtReviews/Weapons'/HERE.parent.name/'Motion_R3/Review.html'
        page=return_page.read_text(encoding='utf8')
        page=page.replace('R5 / MOTION 03','R6 / MOTION 04')
        page=page.replace('<a style="color:#e8c68f" href="AP_Sprint_AB.mp4">战术冲刺 · 同机位前后对照</a>　 ·　','')
        (MOV/'Review.html').write_text(page.replace('Cycles_1580.png','AP_All_60_1580.jpg'),encoding='utf8')
    else:
        runpy.run_path(str(LIB/'film.py'),run_name='__main__')
