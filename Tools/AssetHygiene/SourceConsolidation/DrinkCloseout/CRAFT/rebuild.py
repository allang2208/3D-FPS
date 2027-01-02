"""Run from the FPSGAME root. The tag is determined by the installed entry directory."""
from pathlib import Path
import argparse,sys

HERE=Path(__file__).resolve().parent
sys.dont_write_bytecode=True
sys.path.insert(0,str(HERE.parent/"SPIRIT"))
from pipeline import execute
from compare import compare

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage",choices=["trial","official"])
    p.add_argument("batch")
    args=p.parse_args()
    job=execute(HERE.name,args.stage,args.batch)
    compare(job)
