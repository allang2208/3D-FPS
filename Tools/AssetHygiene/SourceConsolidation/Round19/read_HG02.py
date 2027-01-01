from pathlib import Path
p=Path(__file__).resolve().with_name('harvest.py')
exec(compile(p.read_bytes(),str(p),'exec'),globals())
