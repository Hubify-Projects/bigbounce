"""Independent native scores and higher-resolution readback of CMB fits."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
import json
import multiprocessing as mp
from pathlib import Path

from cobaya.likelihoods.bao.desi_dr2.desi_bao_all import desi_bao_all
import numpy as np
from scipy.optimize import minimize_scalar

from profile import CMB, COORD, bao_check, predict


def native_calibration(cmb,spectra,start):
    """Reprofile calibrations against actual released SRoll2 steps near the CMB fit."""
    cmb.select(spectra)
    ee = cmb.spectra["ee"][2:30]/cmb.sroll._stepEE
    floor = max(.97,start[0]-.002)
    ceiling = min(1.03,start[0]+.002)
    candidates = {floor,ceiling,float(start[0])}
    for v in ee:
        first = max(1,int(np.ceil(v/ceiling**2)))
        last = int(np.floor(v/floor**2))
        edges = np.sqrt(v/np.arange(first,last+1))
        candidates.update(float(e) for e in edges if floor<e<ceiling)
    edges = np.array(sorted(candidates))
    inv = cmb.components["act_dr6_lite"].inv_cov
    act = cmb.components["act_dr6_lite"]
    basis = np.zeros((len(act.data_vec),3))
    for row in act.spec_meta:
        band = row["window"].weight.T@cmb.spectra[row["pol"]][row["window"].values]
        basis[row["idx"],row["pol"].count("e")] = band
    gram, cross = basis.T@inv@basis, basis.T@inv@act.data_vec

    def p_opt(a):
        # Derivative of the quartic ACT score in the inverse polarization efficiency.
        q = gram/a**4
        d = cross/a**2
        roots = np.polynomial.polynomial.polyroots(
            [2*(q[0,1]-d[1]),2*(2*q[0,2]+q[1,1]-2*d[2]),6*q[1,2],4*q[2,2]])
        test = [1/1.1,1/.9]+[r.real for r in roots if abs(r.imag)<1e-9 and 1/1.1<r.real<1/.9]
        def value(t):
            x=np.array([1.,t,t*t])
            return x@q@x-2*d@x
        return 1/min(test,key=value)

    def native(a):
        p = p_opt(a)
        return sum(cmb.terms((a,p),False).values())
    # Optimize within every table interval in the local A window.
    # Endpoints just inside each interval preserve its discrete table state.
    best = [(native(a),a) for a in (floor,ceiling,float(start[0]))]
    for i in range(len(edges)-1):
        lo,hi = np.nextafter(edges[i],edges[i+1]),np.nextafter(edges[i+1],edges[i])
        if lo>=hi:
            continue
        opt = minimize_scalar(native,bounds=(lo,hi),method="bounded",options={"xatol":1e-9})
        best.extend([(native(lo),lo),(native(hi),hi),(native(opt.x),float(opt.x))])
    score,a = min(best)
    assert floor+1e-6<a<ceiling-1e-6
    p = p_opt(a)
    return {"score":float(score),"calibration":[a,p],"native_components":cmb.terms((a,p),False),
            "a_intervals":len(edges)-1,"a_search":[floor,ceiling]}


def evaluate(job, packages, lmax, accuracy):
    row, model = job
    cmb=CMB(packages)
    bao=desi_bao_all(packages_path=packages)
    z=np.unique(bao.data["z"])
    x=[row["fit_parameters"][k] for k in COORD]
    theory=predict(model,x,z,accuracy,lmax)
    smooth_cal,smooth_value=cmb.calibrate(theory["spectra"])
    check=native_calibration(cmb,theory["spectra"],smooth_cal)
    held=bao_check(bao,theory,z)
    data_dir=Path(packages)/"data/bao_data/desi_bao_dr2"
    mean=np.loadtxt(data_dir/"desi_gaussian_bao_ALL_GCcomb_mean.txt",usecols=1)
    cov=np.loadtxt(data_dir/"desi_gaussian_bao_ALL_GCcomb_cov.txt")
    difference=mean-held["predictions_in_release_order"]
    assert len(difference)==13
    assert np.isclose(difference@np.linalg.solve(cov,difference),held["score"],rtol=1e-11)
    return {"draw_id":row["draw_id"],"native_minus_smoothed_score":check["score"]-smooth_value,
            "bao_dr2":held,"native_cmb":check,"smooth_cmb_score":smooth_value}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("draws",type=Path)
    p.add_argument("fit",type=Path)
    p.add_argument("packages")
    p.add_argument("output",type=Path)
    p.add_argument("--accuracy",type=float,default=1.25)
    p.add_argument("--lmax",type=int,default=8050)
    args=p.parse_args()
    draw={None:(None,0.)}
    with np.load(args.draws) as d:
        draw.update({int(i):(float(theta),10**float(m)) for i,theta,m in
                     zip(d["ids"],d["angle"],d["log_mass"],strict=True)})
    rows=json.loads(args.fit.read_text())["results"]
    run=partial(evaluate,packages=args.packages,lmax=args.lmax,accuracy=args.accuracy)
    with ProcessPoolExecutor(max_workers=3,mp_context=mp.get_context("spawn")) as pool:
        checked=list(pool.map(run,[(r,draw[r["draw_id"]]) for r in rows]))
    args.output.write_text(json.dumps({"lmax":args.lmax,"accuracy":args.accuracy,"checks":checked},
                                      indent=2,allow_nan=False)+"\n")
