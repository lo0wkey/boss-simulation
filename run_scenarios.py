from boss_sim import *
import numpy as np
N=300
def line(name, reps, cost):
    s = summarize(reps)
    print(f"{name:34s} avg {s['avg_time'][0]:5.1f} +-{(s['avg_time'][2]-s['avg_time'][1])/2:3.1f} <=2h {s['pct_2h'][0]:5.1f}%  last {clock(s['last_release'][0]):>8s}  by5PM {s['pct_reps_done_by_5pm']:5.1f}%  "
          f"cost P{cost:>9,}  avgOK={s['targets']['avg<=45']} 2hOK={s['targets']['95%<=2h']}")
A = lambda n: max(0, n-6)*900*13
print("-- S1 (assessors only)")
for a in (6,7,8,9,12):
    line(f"assessors={a}", replicate(N, assessors=a), A(a))
print("-- single options")
line("S2 B 40%", replicate(N, adoption=0.4), 150000)
line("S3 C even arrivals", replicate(N, even_arrivals=True), 50000)
print("-- combinations (candidate S4)")
line("B40 + C, 6 assessors", replicate(N, adoption=0.4, even_arrivals=True), 200000)
line("B40 + 7 assessors", replicate(N, adoption=0.4, assessors=7), 150000+A(7))
line("C + 7 assessors", replicate(N, even_arrivals=True, assessors=7), 50000+A(7))
line("C + 8 assessors", replicate(N, even_arrivals=True, assessors=8), 50000+A(8))
line("B40 + C + 7 assessors", replicate(N, adoption=0.4, even_arrivals=True, assessors=7), 200000+A(7))
line("B60 + C, 6 assessors", replicate(N, adoption=0.6, even_arrivals=True), 200000)
line("7 assessors, p_missing=0 (ideal docs)", replicate(N, assessors=7, p_missing=0.0), A(7))
