from pathlib import Path
exec(compile(Path(__file__).with_name('make.py').read_text(encoding='utf-8-sig').split('def main():')[0],__file__,'exec'))
def run():
    old=read(root/'replacements.json')
    archive=root/'replacements_pre_far.json'
    if not archive.exists():save(archive,old)
    for i,r in enumerate(read(root/'far_jobs.json')):
        check(r)
        old[r['id']]={n:r[n]for n in ('dest','patch','file','far_cm','prior_dest')}
        if i%3==2:gc.collect();u.GuardPoseLibrary.free_batch()
    save(root/'replacements.json',old)
    u.log('CARRY_DISTANCE '+str(len(old)))
run()
