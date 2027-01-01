"""Separate, read-only socket capture after the M16 work has already finished."""
from pathlib import Path
p=Path(__file__).resolve().with_name("capture_ue.py")
exec(compile(p.read_bytes(),str(p),"exec"),globals())
