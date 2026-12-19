"""Keep the build prerequisite separate from the two gameplay edits."""
from archive import archive, keep, entries, job, tool, root, Path, json
rel=Path('Source/FPSGAME/UI/StockFitCapture.inl')
branch=Path('BuildDependency')
start=len(entries)
keep(job/'Before'/rel.name,branch/'Before'/rel)
keep(root/rel,branch/'Release'/rel)
(archive/branch/'Files.json').write_text(json.dumps(dict(files=entries[start:]),indent=2),encoding='utf-8')
print('Saved separate compatibility snapshot',archive/branch)
