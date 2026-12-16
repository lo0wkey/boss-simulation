"""
verify.py - Verification and validation checks (Part 4).
Run:  python verify.py
"""
import numpy as np
from boss_sim import replicate, summarize, STATIONS

print("VERIFICATION")
reps = replicate(30)
ok = all(r["n_arrived"] == r["n_served"] for r in reps)
print(f"  V1 arrivals equal departures in all 30 replications: {ok}")

r0 = replicate(30, p_missing=0.0)
print(f"  V2 missing-documents rate 0% -> times the loop was used: {sum(r['loops'] for r in r0)} (expected 0)")

rl = replicate(30, arrival_mult=0.02)
avg = np.mean([r["avg_time"] for r in rl])
q = np.mean([r["avgq_Assessment"] for r in rl])
print(f"  V3 almost no arrivals -> average assessment queue {q:.3f} (about 0); average time {avg:.1f} min")
print("     (pure service is about 2+8+4+3 = 17 min; the loop adds about 0.15 x (30+8) = 5.7 min, so about 23 min is expected)")

print("\nVALIDATION (baseline vs Table 3 of the brief)")
s = summarize(replicate(300))
m = s["avg_time"][0]
print(f"  Average time in BOSS: model {m:.1f} min vs observed 76 min -> error {abs(m-76)/76*100:.1f}%")
print(f"  Applicants served:    model {s['n_served'][0]:.0f} vs observed 334")
print(f"  Waiting at 10:00 AM:  model {s['q_at_10am'][0]:.0f} vs observed about 31")
