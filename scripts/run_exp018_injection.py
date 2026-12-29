#!/usr/bin/env python3
"""EXP-018 follow-up: does the retrained model still prefer bursty or narrowband signals?

Injects a 5%-wide pulse at S/N 8, 12 and 20 into the fresh EXP-018 noise plots (never used in
training), as in EXP-013: steady and broadband, in 20% of the time, or in 25% of the band.
Repeated with the plot's own DM curve and with a clean central DM peak. Prints aggregates.

    PSC_ROOT=<checkout with the local data> python scripts/run_exp018_injection.py
"""
import csv, json, os, pickle, sys
from pathlib import Path

import numpy as np

os.environ["EXP018_LABELS"]="corrected"
sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
from concurrent.futures import ProcessPoolExecutor
import run_exp018 as X
from src.exp018 import model as M
from src.injection import inject_pulse
O=X.OUT
def job(p):
    d=json.loads((O/'fresh_raw'/f'{p}.json').read_text()); out=[]
    for snr in (8,12,20):
        for v,(b,t) in {'steady':(1,1),'bursty':(1,.2),'narrow':(.25,1)}.items():
            for dm in (0,1):
                rng=np.random.default_rng(int(p)%2**31+snr)
                f,tt,_=inject_pulse(np.array(d['FvP'],float),np.array(d['TvP'],float),snr,.05,rng,b,t)
                q={**d,'FvP':f,'TvP':tt}
                if dm:
                    n=len(d['DMc']); x=np.linspace(-1,1,n); q['DMc']=list(np.array(d['DMc'],float).mean()*(1+2*np.exp(-.5*(x/.15)**2))+np.random.default_rng(1).normal(0,.02,n))
                out.append(((snr,v,dm),*M.candidate_inputs(q)))
    return p,out
if __name__=='__main__':
    ids=[(r['plot_id'],r['survey']) for r in csv.DictReader(open(O/'fresh_list.csv')) if r['tab']=='noise' and (O/'fresh_raw'/f"{r['plot_id']}.json").exists()]
    F=pickle.load(open(O/'final_corrected.pkl','rb'))
    with ProcessPoolExecutor(8) as P: res=list(P.map(job,[i[0] for i in ids]))
    keys=[k for k,_,_ in res[0][1]]
    f=np.array([[r[1] for r in o] for _,o in res]); im=np.array([[r[2] for r in o] for _,o in res]).astype(np.float32)
    s=M.predict(F,f.reshape(-1,f.shape[-1]),im.reshape(-1,2,32,32))['B_dm'].reshape(len(ids),-1)
    sv=np.array([i[1] for i in ids])
    for u in('ao327','gbncc'):
        for dm in(0,1):
            for snr in(8,12,20):
                g={v:s[sv==u][:,keys.index((snr,v,dm))] for v in('steady','bursty','narrow')}
                print(u,'dmpeak' if dm else 'hostdm',snr,{v:round(float(np.median(x)),2) for v,x in g.items()},'steady-bursty %.2f steady-narrow %.2f'%(np.median(g['steady']-g['bursty']),np.median(g['steady']-g['narrow'])))
