from pathlib import Path
import numpy as np
import matplotlib.pyplot as plt
from command_shape import CommandShape
d=Path(__file__).parent
ns={'__file__':str(d/'analyze.py')}
exec((d/'analyze.py').read_text().split('metrics=[];replay=')[0],ns)
s,t,ft,m,w,y,o,idx,upper,knots,ev,starts=ns['read']('20261127_152859')
center=25.175
f,ax=plt.subplots(2,1,figsize=(10,6),sharex=True)
for a,j in zip(ax,[1,2]):
    a.step(t,upper[:,j],where='post',label='Selected upper policy knot',color='#9886a8',alpha=.8,lw=1)
    a.plot(t,m[:,j],label='Interpolated policy',color='#953592')
    a.plot(t,w[:,j],label='Sent goal',color='#ed8724',ls='--')
    a.plot(ft,y[:,j],label='Measured',color='#007774')
    a.axvline(center,ls=':',color='black')
    a.set_ylabel(ns['labels'][j]+' (deg)')
    a.grid(alpha=.2);a.set_ylim(np.min(np.r_[m[abs(t-center)<1.0,j],upper[abs(t-center)<1.0,j],y[abs(ft-center)<1.0,j]])-5,np.max(np.r_[m[abs(t-center)<1.0,j],upper[abs(t-center)<1.0,j],y[abs(ft-center)<1.0,j]])+5)
ax[0].legend(ncol=2,fontsize=8);ax[-1].set_xlim(center-.8,center+1.0);ax[-1].set_xlabel('Seconds after READY');f.suptitle('B / blue | physical live 20261127_152859 | chunk transition');f.tight_layout();f.savefig(d/'boundary_zoom.png',dpi=300)
