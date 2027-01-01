"""Offline current-edition rebuild. No live UE, comparison folder, old recipe or storage receipt is read."""
from edition18 import *
if __name__=='__main__':
    g,label=sys.argv[1:]
    require(g in GUN and re.fullmatch('[A-Za-z0-9][A-Za-z0-9_-]{2,60}',label),label)
    b=ROOT/'Work'/label
    run(g,b,True)
    print(g,b)
