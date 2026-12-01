"""Section 2 · autoscaling policies.  YOU EDIT THIS FILE (policy_queue).

A policy is called every DECIDE_EVERY seconds with an observation and a dict it may use
as memory. It returns the number of workers it wants (the controller clamps to [MIN, MAX]).

    Obs fields:
      t            seconds since start
      waiting      tasks in the queue, not started
      running      tasks being served right now
      ready        workers that finished cold start and take work
      starting     workers still in cold start (they cost money, serve nothing)
      cpu          mean CPU utilisation of ready workers, 0..1
      cold_s       cold start of one worker, seconds (from your Section 1 result)
      capacity     tasks/s one ready worker can serve
"""
from __future__ import annotations

import math
from dataclasses import dataclass

MIN_WORKERS, MAX_WORKERS = 1, 16
DECIDE_EVERY = 5


@dataclass
class Obs:
    t: float
    waiting: int
    running: int
    ready: int
    starting: int
    cpu: float
    cold_s: float
    capacity: float


def policy_cpu(obs: Obs, mem: dict) -> int:
    """Baseline, shaped like the Kubernetes HPA: desired = ceil(current * metric / target),
    tolerance 10 %, scale-down only after the recommendation has stayed lower for 30 s."""
    target, tol, window = 0.60, 0.10, 30
    current = obs.ready + obs.starting
    ratio = obs.cpu / target
    desired = current if abs(ratio - 1) <= tol else math.ceil(current * ratio)
    hist = mem.setdefault("recs", [])
    hist.append((obs.t, desired))
    mem["recs"] = hist = [(t, d) for t, d in hist if obs.t - t <= window]
    if desired < current:
        desired = max(d for _, d in hist)
    return desired


def policy_queue(obs: Obs, mem: dict) -> int:
    """TODO (section 2, stage 6): scale on the work that is waiting, not on CPU.

    Things a good answer thinks about (no formula given on purpose):
      * how much work one worker clears per decision interval
      * workers that are still starting will help soon, but not now
      * a burst that lasts less than one cold start
      * scaling down too eagerly, then paying the cold start again
    """
    cap = max(obs.capacity, 1e-9)
    # arrival rate over the last interval: what was served + how much the queue grew
    prev = mem.get("waiting", 0)
    rate_now = obs.running + max(0, obs.waiting - prev) / DECIDE_EVERY
    rate = 0.5 * rate_now + 0.5 * mem.get("rate", rate_now)     # smooth Poisson noise
    mem["waiting"], mem["rate"] = obs.waiting, rate

    # steady state: enough workers for the arrival rate (~85 % busy)
    steady = rate / (cap * 0.85)
    # backlog: clear the queue within the time a new worker needs to become useful
    horizon = max(DECIDE_EVERY, obs.cold_s)
    backlog = obs.waiting / (cap * horizon)
    want = math.ceil(steady + backlog)

    # starting workers already count in `ready + starting`, so returning `want` never double counts.
    current = obs.ready + obs.starting
    if want >= current:
        mem["low_since"] = None
        return want
    # scale down only after the lower need has held for one cold start (else we pay it again)
    low_since = mem.get("low_since") or obs.t
    mem["low_since"] = low_since
    if obs.t - low_since >= max(obs.cold_s, 2 * DECIDE_EVERY):
        return max(want, current - 2)                           # step down gently
    return current


POLICIES = {"cpu": policy_cpu, "queue": policy_queue}
