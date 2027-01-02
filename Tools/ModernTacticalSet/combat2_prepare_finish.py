"""Prepare only the two R2 backpack wrappers. The historical calf renderer is preserved with B-08."""
from pathlib import Path
T=Path(__file__).resolve().parent
for kind in ['capture','save']:
    # These revision writers can receive task-specific resume changes after
    # initial preparation. Their live versions are authoritative thereafter.
    if (T/f'combat2_backpack_{kind}.py').exists():continue
    source=(T/f'backpack_{kind}.py').read_text(encoding='utf-8')
    source=source.replace('ModernTacticalFitR320261114','ModernTacticalShirtR220261114')
    if kind=='capture':
        source=source.replace("'ModernTacticalEarth20261114']","'ModernTacticalEarth20261114','ModernTacticalFitR320261114']")
    (T/f'combat2_backpack_{kind}.py').write_text(source,encoding='utf-8')
print('TS01_COMBAT2_FINISH_PRODUCERS_READY')
