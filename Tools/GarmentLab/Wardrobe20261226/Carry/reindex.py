from pathlib import Path
exec(compile(Path(__file__).with_name('make.py').read_text(encoding='utf-8-sig').split('def main():')[0],__file__,'exec'))
file=root/'replacements.json'
changes=read(file)
for r in read(root/'corner_jobs.json'):
    check(r)
    changes[r['id']]={k:r[k]for k in ['dest','file','patch','corner_groups']}
    save(file,changes)
    gc.collect();u.GuardPoseLibrary.free_batch()
u.log('CARRY_REINDEX '+str(len(changes)))
