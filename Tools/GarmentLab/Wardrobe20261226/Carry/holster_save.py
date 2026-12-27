from pathlib import Path
exec(compile(Path(__file__).with_name('make.py').read_text(encoding='utf-8-sig').split('def main():')[0],__file__,'exec'))
def run():
    old=read(root/'replacements.json')
    archive=root/'replacements_pre_holster.json'
    if not archive.exists():save(archive,old)
    for i,r in enumerate(read(root/'holster_jobs.json')):
        check(r)
        old[r['id']]={n:r[n]for n in ('dest','patch','file','previous_mount','quiver_motion','old_motion','rake_matrix','shift_cm')}
        if i%3==2:gc.collect();u.GuardPoseLibrary.free_batch()
    save(root/'replacements.json',old)
    u.log('CARRY_HOLSTER '+str(len(old)))
run()
