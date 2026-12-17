from nest import *
folder=W/'Package'/'UV'
folder.mkdir(parents=True,exist_ok=True)
cards=[];rows=[]
for file in sorted(W.glob('*_UV.npz')):
 key=file.stem[:-3]
 data=np.load(W/(key+'.npz'));uv=np.load(file)
 palette=[[188,216,235],[170,121,161],[188,163,111],[133,139,214],[171,188,195],[156,100,114],[176,195,228]]
 field=np.empty((4096,4096,3),np.uint8);field[:]=(25,22,20)
 for j,ob in enumerate(data['names']):
  tris=uv[str(j)][data[str(j)+'tri']].astype(float)
  mask=fill(tris*4096,4096,4096)
  outline=cv2.erode(mask,np.ones((3,3),np.uint8))
  field[mask>0]=(214,208,210)
  field[outline>0]=palette[j%7]
 field=field[::-1]
 cv2.imwrite(str(folder/(key+'.png')),field)
 stats=json.loads((W/(key+'_packing.json')).read_text())
 rows.append(dict(atlas=key,**stats))
 card=np.empty((842,795,3),np.uint8);card[:]=(27,24,22)
 card[59:826,14:781]=cv2.resize(field,(767,767),interpolation=cv2.INTER_AREA)
 cv2.putText(card,key.replace('_','  /  ').upper(),(16,39),cv2.FONT_HERSHEY_SIMPLEX,.82,(214,220,233),2,cv2.LINE_AA)
 cv2.putText(card,'4096 x 4096      %.2f %%'%(stats['tri_area']*100),(474,39),cv2.FONT_HERSHEY_SIMPLEX,.68,(185,177,235),1,cv2.LINE_AA)
 cards.append(card)
cv2.imwrite(str(W/'Gallery'/'UV_Overview.png'),np.vstack([np.hstack(cards[:2]),np.hstack(cards[2:])]))
(folder/'layout.json').write_text(json.dumps(rows,indent=2))
