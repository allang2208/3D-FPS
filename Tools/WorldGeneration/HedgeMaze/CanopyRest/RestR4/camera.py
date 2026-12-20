"""Compile the disposable T8 point-of-view module in an isolated copy. Never link to a project game module."""
from pathlib import Path
import sys,os,json,shutil,subprocess
here=Path(__file__).resolve().parent
source=(here.parent/'GameR2/capture.py').read_text(encoding='utf-8-sig')
start=source.index("i=text.index")
end=source.index("(base/'CourtObserver.cpp').write_text")
source=source[:start]+"""text=text[:text.index('namespace CourtObservation')]+(here/'motion.inl').read_text(encoding='utf8')+text[text.index('class FCourtObserver'):]
text=text.replace('Run->Record(TEXT("START ")','Run->bSide=FParse::Param(FCommandLine::Get(),TEXT("RestSide"));Run->Record(TEXT("START ")')
"""+source[end:]
exec(compile(source,'Rest camera','exec'))
