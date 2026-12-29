"""Contact prints of unmodified preview captures, with timing and variant labels outside the image."""
import sys
from compose import *

def print_frame(src,f,w,action,note):
    frame_name=f'detail_0_{f:04}.png'
    paths=[src/frame_name,src/frame_name.replace('detail_0','detail_1')]
    tiles=[cv2.resize(cv2.imread(str(p)),(w,9*w//16),interpolation=cv2.INTER_AREA) for p in paths]
    cap=band(w*2+4,50,[(24,25, f'{f/60:.2f} s    /    {note}',19,'#c7d4e3','lm',False)])
    return np.vstack([header(w,action),np.hstack([tiles[0],np.full((len(tiles[0]),4,3),[45,35,29],np.uint8),tiles[1]]),cap])

if __name__=='__main__':
    root=work/sys.argv[1]
    dest=Path(sys.argv[2])
    dest.mkdir(parents=True,exist_ok=True)
    intro=print_frame(root/'reload',18,800,'reload','抽出弹匣  ·  袖缘内侧可见深色布片')
    other=print_frame(root/'swing',17,800,'swing','举剑  ·  对照上缘弧度与银线位置')
    cv2.imwrite(str(dest/'wrist-proof.png'),np.vstack([intro,other]))
