import json, csv
from pathlib import Path
import numpy as np
from scipy import signal
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from command_shape import CommandShape
root=Path.home()/'so101_vla/runs'
out=Path(__file__).parent
runs=['20261127_152859','20261120_165034','20261120_164554']
labels=['Shoulder pan','Shoulder lift','Elbow','Wrist flex','Wrist roll','Gripper']
fs=40
def median(a):
    return float(np.median(a)) if len(a) else None
def q(a,p):
    return float(np.percentile(a,p)) if len(a) else None
def rms(a): return float(np.sqrt(np.mean(a*a)))
def on_grid(t,x,g): return np.array([np.interp(g,t,z) for z in x.T]).T
def band(x):
    return signal.sosfiltfilt(signal.butter(3,[2,8],btype='bandpass',fs=fs,output='sos'),x,axis=0)
def lag(a,b,max_ms):
    # Signed velocity, mild 3 Hz low-pass, then correlation; positive = b follows a.
    filt=signal.butter(2,3,fs=fs,output='sos')
    a,b=[np.diff(signal.sosfiltfilt(filt,x)) for x in (a,b)]
    # Fractional-grid optimum with bounded range.
    def corr(k):
        x,y=(a[:-k],b[k:]) if k>0 else (a,b)
        return np.corrcoef(x,y)[0,1] if np.std(y)>1e-9 and np.std(x)>1e-9 else 0
    scores=[corr(k) for k in range(round(max_ms*fs/1000)+1)]
    i=int(np.argmax(scores)); k=float(i)
    if 0<i<len(scores)-1:
        a0,b0,c0=scores[i-1:i+2]
        if a0-2*b0+c0<0:k+=.5*(a0-c0)/(a0-2*b0+c0)
    return (float(k*1000/fs) if scores[i]>=.3 and i<len(scores)-1 else None),float(scores[i])
def plateaus(w,y):
    # Non-overlapping dwells following >=2 units of command motion.
    overs=[]; settled=[]; total=0;period=[];amplitudes=[]
    i=12
    while i+30<len(w):
        seg=w[i:i+30];target=np.median(seg)
        step=target-w[i-12]
        if np.ptp(seg)>.8 or abs(step)<2:
            i+=1;continue
        yy=y[i:i+30];total+=1
        overs.append(max(0,float(np.max(np.sign(step)*(yy-target)))))
        ok=np.abs(yy-target)<=1
        for j in range(len(ok)-7):
            if np.all(ok[j:j+8]):
                settled.append(j*1000/fs);break
        i+=30
    # Near-stationary command: detect >=3 same-direction peaks and two similar periods.
    for i in range(0,len(w)-59,60):
        ww=w[i:i+60]; yy=y[i:i+60]
        if np.ptp(ww)>.8:continue
        resid=signal.detrend(yy)
        peaks,props=signal.find_peaks(resid,prominence=.35,distance=4)
        if len(peaks)<3:continue
        intervals=np.diff(peaks)/fs
        if not (.10<=np.median(intervals)<=.55 and np.std(intervals)/np.mean(intervals)<.25):continue
        period.append(float(np.median(intervals)*1000));amplitudes.append(float(np.median(props['prominences'])/2))
    return dict(dwells=total,overshoot=median(overs),settled=len(settled),settle_ms=median(settled),osc_windows=len(period),period_ms=median(period),amplitude=median(amplitudes))
def read(rid):
    d=root/rid;summary=json.loads((d/'summary.json').read_bytes())
    goals=[];knots=[];latest_bulk=None;starts={};events=[]; times=[]
    for line in (d/'steps.jsonl').open():
        r=json.loads(line);ev=r.get('event')
        if ev=='ready': ready=r['monotonic_s']
        elif ev=='thermal_cycle': latest_bulk=r['bulk_observed_monotonic_s']
        elif ev=='inference' and not r.get('discarded'):knots.append(np.array(r['incoming_actions']))
        elif ev=='loop_timing':times.append((r['loop_start_s'],r['time_s']))
        elif ev=='grasp_event':events.append(r['time_s'])
        elif ev=='goal_transmitted' and r.get('model') is not None:
            goals.append((r['time_s'],latest_bulk-ready,r['model'],r['wire_normalized'],r['feedback']['state'],r['raw_upper_origin'],r['raw_upper_index'],r['raw_upper']))
    t,ft,m,w,y,o,idx,upper=map(np.asarray,zip(*goals))
    times=np.asarray(times)
    k=np.searchsorted(times[:,1],t-1e-7);k=np.clip(k,0,len(times)-1)
    return summary,t,ft,m,w,y,o,idx,upper,knots,events,times[k,0]
metrics=[];replay=[];runmeta=[]
for rid in runs:
    sm,t,ft,m,w,y,o,idx,up,knots,events,tstart=read(rid)
    grid=np.arange(max(t[0],ft[0]),min(t[-1],ft[-1]),1/fs)
    M,W,Y=on_grid(t,m,grid),on_grid(t,w,grid),on_grid(ft,y,grid)
    bm,bw,by=map(band,(M,W,Y))
    changes=np.flatnonzero(np.diff(o)!=0)+1
    drow=np.vstack([np.abs(np.diff(k,axis=0)) for k in knots if len(k)>1])
    runmeta.append(dict(run=rid,speed=sm['speed'],seconds=sm['elapsed_s'],steps=int(len(t)),chunks=len(knots),boundaries=len(changes),gaps_over_100ms=int(sum(np.diff(t)>.1)),feedback_gaps_over_100ms=int(sum(np.diff(ft)>.1)),flags=sm.get('motion_options')))
    fig,ax=plt.subplots(3,2,figsize=(15,8),sharex=True)
    fig.suptitle(f'{rid}  |  Physical live tracking  |  legacy {sm["speed"]}x')
    for j,axis in enumerate(ax.flat):
        for x,v,color,name in ((t,m,'#9c639d','Policy'),(t,w,'#ed8c2f','Sent goal'),(ft,y,'#137382','Measured')):
            axis.plot(x,v[:,j],lw=.85,color=color,label=name)
        axis.set_title(labels[j]+'  ('+('points' if j==5 else 'deg')+')')
        axis.grid(alpha=.2)
        if j>=4:axis.set_xlabel('Seconds after READY')
        if j==0:axis.legend(ncol=3,fontsize=8)
        delay,cor=lag(W[:,j],Y[:,j],600)
        metrics.append(dict(run=rid,axis=labels[j],lag_ms=delay,lag_corr=cor,model_band=rms(bm[:,j]),wire_band=rms(bw[:,j]),actual_band=rms(by[:,j]),within_chunk_d95=q(drow[:,j],95),boundary_d95=q(np.abs(up[changes,j]-up[changes-1,j]),95),mae=float(np.mean(abs(W[:,j]-Y[:,j]))),**plateaus(W[:,j],Y[:,j])))
    fig.tight_layout();fig.savefig(out/(rid+'.png'),dpi=300);plt.close(fig)
    # B 0.5 recording supplies only a time-stretched open-loop 0.4 proxy.
    scale=sm['speed']/.4
    ts=tstart*scale
    g=np.arange(ts[0],ts[-1],1/fs)
    orig=on_grid(ts,m,g)
    for mode in ('off','lowpass','slew','boundary'):
        shape=CommandShape(mode)
        shaped=np.array([shape.apply(row.tolist(),now,int(ori)) for row,now,ori in zip(m,ts,o)])
        assert np.array_equal(m[:,-1],shaped[:,-1])
        if mode=='off':assert np.array_equal(m,shaped)
        z=on_grid(ts,shaped,g);ratio=rms(band(z)[:,:5])/rms(band(orig)[:,:5]);lags=[lag(orig[:,j],z[:,j],500)[0] for j in range(5)]
        replay.append(dict(run=rid,mode=mode,hf_change_pct=100*(ratio-1),lag_ms=median([v for v in lags if v is not None]),axis_lag_ms=lags,cmd_diff_mae=float(np.mean(np.abs(z[:,:5]-orig[:,:5]))),gripper_change=0))
for name,rows in [('axis_metrics',metrics),('replay',replay),('runs',runmeta)]:
    (out/(name+'.json')).write_text(json.dumps(rows,indent=2,allow_nan=False))
    with (out/(name+'.csv')).open('w') as f:
        writer=csv.DictWriter(f,fieldnames=rows[0]);writer.writeheader();writer.writerows(rows)
print(json.dumps(replay,allow_nan=False))
