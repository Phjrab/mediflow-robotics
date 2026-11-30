import json
from pathlib import Path
import numpy as np
from scipy import signal
from PIL import Image,ImageDraw
from datetime import datetime
from command_shape import CommandShape
out=Path(__file__).parent
ns={}
src=(out/'analyze.py').read_text().split('metrics=[];replay=')[0]
exec(compile(src,'analyze.py','exec'),dict(__file__=str(out/'analyze.py')),ns) if False else None
ns={'__file__':str(out/'analyze.py')};exec(src,ns)
rows=[]
for rid in ns['runs']:
    sm,t,ft,m,w,y,o,idx,up,knots,ev,ts=ns['read'](rid)
    grid=np.arange(max(t[0],ft[0]),min(t[-1],ft[-1]),.025)
    W=ns['on_grid'](t,w,grid);Y=ns['on_grid'](ft,y,grid)
    hf=ns['band'](Y)
    for j in range(6):
        periods=[];amplitudes=[]
        for start in range(0,len(grid)-59,60):
            seg=hf[start:start+60,j]
            peaks,pr=signal.find_peaks(seg,prominence=.35,distance=4)
            if len(peaks)<3:continue
            per=np.diff(peaks)/40
            if np.std(per)/np.mean(per)>.25 or not .125<=np.median(per)<=.5:continue
            periods.append(np.median(per)*1000)
            amplitudes.append(np.median(pr['prominences'])/2)
        rows.append(dict(run=rid,axis=ns['labels'][j],windows=len(periods),period_ms=ns['median'](periods),half_amplitude=ns['median'](amplitudes)))
    if rid.endswith('152859'):
        # Identify strongest consumed chunk change in the two approach joints.
        switches=np.flatnonzero(np.diff(o)!=0)+1
        k=switches[np.argmax(np.max(abs(up[switches,1:3]-up[switches-1,1:3]),axis=1))]
        print('boundary',t[k],up[k-1].tolist(),up[k].tolist(),m[k-1].tolist(),m[k].tolist())
        d=ns['root']/rid
        frames={}
        for p in d.glob('grasp_*/event.json'):
            e=json.loads(p.read_bytes())
            for img in (p.parent/'ceiling_oblique').glob('*.jpg'):
                try: at=e['time_s']+float(img.stem.split('_')[-1])
                except ValueError:continue
                frames[at]=img
        if frames:
            times=sorted(frames)
            chosen=[min(times,key=lambda z:abs(z-(t[k]+offset))) for offset in (-.5,0,.5)]
            sheet=Image.new('RGB',(960,205),'white');draw=ImageDraw.Draw(sheet)
            for col,at in enumerate(chosen):
                im=Image.open(frames[at]);im.thumbnail((315,180));sheet.paste(im,(320*col,20));draw.text((320*col+4,4),f'READY +{at:.3f}s',fill='black')
            sheet.save(out/'boundary_frames.jpg',quality=90)
            print('video',chosen)
(out/'moving_oscillation.json').write_text(json.dumps(rows,indent=2))
print('B motion',rows[:6])
