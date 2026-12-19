from setup8 import *
sys.path.insert(0,str(here))
load7('sample.py',globals(),[("'reload':'reload'", "'reload':'reload','fire':'fire','empty':'reload_empty','last':'fire_last'"),("'reload':79","'reload':79,'fire':103,'reload_empty':81,'fire_last':105")])
# The fire entry is played at 50/30 by mg_viewmodel/shared.lua. The stored poses are still at 30 Hz.
class PlayingClip(Clip):
    def __init__(self,name):
        super().__init__(name)
        self.playback=50 if name=='fire' else 30
        self.duration=(self.count-1)/self.playback
    def sample(self,times):
        import numpy as np
        return super().sample(np.asarray(times)*(self.playback/30))
Clip=PlayingClip
