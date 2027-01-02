"""Retired publisher. Offline export to a new directory only."""
def export_inputs():
    from pathlib import Path
    import sys, runpy
    if "unreal" in sys.modules or len(sys.argv)!=2 or sys.argv[1].startswith("-"):
        raise RuntimeError("Use system Python with a new output directory. No in-place publishing.")
    project=Path(__file__).resolve().parents[2]
    runpy.run_path(str(project / "SourceAssets/ProductionMasters_20261228/Branches69/BRN-FEEDBACK-R01/rebuild.py"),run_name="__main__")
if __name__=="__main__":
    export_inputs()
