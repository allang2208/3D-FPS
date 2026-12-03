"""Reuse the R3 asset importer without touching the previously saved R3 stage."""
from pathlib import Path
import os

recipe=Path(__file__).resolve().parents[1]/"UEImport/ue_exterior.py"
source=recipe.read_text(encoding="utf-8-sig")
cut=source.index("source=ue.load_asset(R2)")
source=source[:cut]+"BODY=ART/'R3/PocketFinish'\nRELEASE=RELEASE/'PocketFinish'\n"+source[cut:]
exec(compile(source,str(recipe),"exec"),{"__name__":"__main__","__file__":str(recipe)})
