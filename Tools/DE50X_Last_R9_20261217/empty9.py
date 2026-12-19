from transfer import *
import shell9
shell9.register()
from polish7 import adjust
from refine import refine
if sys.argv[1]=='2':adjust('empty1','empty2',True)
if sys.argv[1]=='3':refine('empty2','empty3')
