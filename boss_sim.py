"""
City of San Gabriel BOSS - discrete-event simulation (SimPy)
PC27 Modelling and Simulation - Final Capstone

One replication simulates one full day: arrivals 8:00 AM - 4:00 PM (time-varying
Poisson), then runs until the last applicant is released.
Time unit = minutes after 8:00 AM  (480 = 4:00 PM gate close, 540 = 5:00 PM).
"""
import simpy
import numpy as np
from scipy import stats

HOURLY_RATE = [50, 60, 55, 40, 25, 45, 35, 20]   # Table 1 (applicants/hour)
GATE_CLOSE = 480                                  # 4:00 PM
FIVE_PM = 540                                     # 5:00 PM
STATIONS = ["Screening", "Assessment", "Payment", "Releasing"]


class Station:
    """A pool of identical staff with a FIFO queue; tracks queue length and busy time."""

    def __init__(self, env, name, capacity):
        self.env, self.name, self.cap = env, name, capacity
        self.res = simpy.Resource(env, capacity)
        self.q = 0            # current queue length (waiting, not in service)
        self.area = 0.0       # integral of queue length over time
        self.last = 0.0
        self.maxq = 0
        self.busy = 0.0       # total staff-minutes of service
        self.served = 0

    def _mark(self):
        now = self.env.now
        self.area += self.q * (now - self.last)
        self.last = now
        self.q = len(self.res.queue)
        self.maxq = max(self.maxq, self.q)

    def serve(self, duration):
        req = self.res.request()
        self._mark()
        yield req
        self._mark()
        yield self.env.timeout(duration)
        self.busy += duration
        self.served += 1
        self.res.release(req)
        self._mark()


def run_once(seed, assessors=6, screeners=3, tellers=4, releasers=3,
             p_missing=0.15, arrival_mult=1.0, adoption=0.0,
             pre_p_missing=0.05, even_arrivals=False, sample_every=5):
    """One replication. Returns a dict of performance measures."""
    g = np.random.default_rng(seed)
    env = simpy.Environment()
    st = {
        "Screening": Station(env, "Screening", screeners),
        "Assessment": Station(env, "Assessment", assessors),
        "Payment": Station(env, "Payment", tellers),
        "Releasing": Station(env, "Releasing", releasers),
    }
    times_in_system = []
    state = {"outstanding": 0, "arrived": 0, "loops": 0, "last_release": 0.0}
    series = []          # (time, assessment queue length)

    def applicant(pre):
        t0 = env.now
        state["outstanding"] += 1
        yield from st["Screening"].serve(g.uniform(1, 3))
        # assessment time: standard Triangular(4,7,13); pre-assessed Triangular(2,3,5)
        def assess_time():
            return g.triangular(2, 3, 5) if pre else g.triangular(4, 7, 13)
        yield from st["Assessment"].serve(assess_time())
        if g.random() < (pre_p_missing if pre else p_missing):
            state["loops"] += 1
            yield env.timeout(g.uniform(15, 45))            # away from the line
            yield from st["Assessment"].serve(assess_time())  # second assessment always passes
        yield from st["Payment"].serve(g.triangular(2, 4, 6))
        yield from st["Releasing"].serve(g.uniform(2, 4))
        times_in_system.append(env.now - t0)
        state["last_release"] = max(state["last_release"], env.now)
        state["outstanding"] -= 1

    def arrivals():
        # piecewise-constant Poisson process: N ~ Poisson(rate) per hour, times uniform in the hour
        events = []
        for h in range(8):
            rate = (41.0 if even_arrivals else HOURLY_RATE[h]) * arrival_mult
            n = g.poisson(rate)
            events += list(g.uniform(h * 60, (h + 1) * 60, n))
        events.sort()
        for t in events:
            yield env.timeout(t - env.now)
            state["arrived"] += 1
            env.process(applicant(g.random() < adoption))

    def sampler():
        while env.now < GATE_CLOSE or state["outstanding"] > 0:
            series.append((env.now, st["Assessment"].q))
            yield env.timeout(sample_every)

    env.process(arrivals())
    env.process(sampler())
    env.run()

    T = state["last_release"]
    for s in st.values():
        s._mark()
    t = np.array(times_in_system)
    out = {
        "n_arrived": state["arrived"],
        "n_served": len(t),
        "loops": state["loops"],
        "avg_time": t.mean(),
        "pct_2h": 100.0 * (t <= 120).mean(),
        "last_release": T,
        "q_at_10am": dict(series).get(120, np.nan),
        "series": series,
    }
    for name, s in st.items():
        out[f"avgq_{name}"] = s.area / T
        out[f"maxq_{name}"] = s.maxq
        out[f"util_{name}"] = 100.0 * s.busy / (s.cap * T)
    return out


def replicate(n=30, seed0=1000, **kw):
    return [run_once(seed0 + i, **kw) for i in range(n)]


def ci95(x):
    x = np.asarray(x, float)
    m = x.mean()
    if len(x) < 2:
        return m, m, m
    h = stats.t.ppf(0.975, len(x) - 1) * x.std(ddof=1) / np.sqrt(len(x))
    return m, m - h, m + h


def summarize(reps, **cfg):
    """Mean and 95% CI for every scalar measure + target check."""
    keys = [k for k in reps[0] if k != "series"]
    s = {k: ci95([r[k] for r in reps]) for k in keys}
    pct_rep_by_5 = 100.0 * np.mean([r["last_release"] <= FIVE_PM for r in reps])
    s["pct_reps_done_by_5pm"] = pct_rep_by_5
    s["targets"] = {
        "avg<=45": s["avg_time"][0] <= 45,
        "95%<=2h": s["pct_2h"][0] >= 95,
        "done_by_5pm": s["last_release"][0] <= FIVE_PM and pct_rep_by_5 >= 95,
    }
    s["all_met"] = all(s["targets"].values())
    return s


def mean_series(reps, upto=600, step=5):
    """Average assessment-queue length by time-of-day across replications."""
    grid = list(range(0, upto + 1, step))
    mat = np.zeros((len(reps), len(grid)))
    for i, r in enumerate(reps):
        d = dict(r["series"])
        mat[i] = [d.get(t, 0) for t in grid]   # after the last release the queue is 0
    return grid, mat.mean(axis=0)


def clock(m):
    h, mi = divmod(int(round(m)), 60)
    return f"{(8 + h - 1) % 12 + 1}:{mi:02d} {'AM' if 8 + h < 12 else 'PM'}"


if __name__ == "__main__":
    reps = replicate(30)
    s = summarize(reps)
    print("BASELINE (S0), 30 replications")
    for k in ["n_arrived", "n_served", "avg_time", "pct_2h", "last_release", "q_at_10am"]:
        m, lo, hi = s[k]
        print(f"  {k:14s} {m:8.2f}   95% CI [{lo:.2f}, {hi:.2f}]")
    for n in STATIONS:
        print(f"  {n:11s} avgQ {s['avgq_'+n][0]:6.2f}  maxQ {s['maxq_'+n][0]:6.1f}  util {s['util_'+n][0]:5.1f}%")
    print("  last release at", clock(s["last_release"][0]))
