
def ac_response(energy_kwh, incentive, beta, m=4):
    """
    How much a home curtails its AC this hour, given an incentive (paper Eqs. 5-7).

    energy_kwh : AC energy the home would use this hour (from ac_kw in ithaca_hourly.csv)
    incentive  : λ, $ per kWh reduced
    beta       : comfort weight for this home's AC (bigger = cares more)
    m          : number of curtailment levels (levels are 0/m, 1/m, ..., m/m)

    returns (reduction_kwh, dissatisfaction)
    """
    best_reduction, best_dissat, best_net = 0.0, 0.0, 0.0
    for q in range(m + 1):
        fraction = q / m
        reduction = fraction * energy_kwh
        payment = incentive * reduction
        dissat = beta * reduction ** 2
        net = payment - dissat
        if net > best_net:
            best_net, best_reduction, best_dissat = net, reduction, dissat
        pass
    return best_reduction, best_dissat

def respond_hour(ac_kwh, grid_kwh, incentives, betas):
    """
    All homes' response for one hour. Each argument is a list with one entry per home.
    returns (reductions, dissats, load_after)
    load_after = total grid load across homes after DR
    """
    reductions = []
    dissats = []
    for ac, lam, beta in zip(ac_kwh, incentives, betas):
        best_reduction, best_dissat = ac_response(ac, lam, beta)
        reductions.append(best_reduction)
        dissats.append(best_dissat)

    load_after = sum(grid_kwh) - sum(reductions)
    return reductions, dissats, load_after

def laundry_response(queue, started, delay, incentive, beta, hours_left, native, max_delay=4):
    """
    Laundry (washer + dryer lumped into one job) for one home in one hour: run the next
    hour of the job now, or push the whole job back one hour (paper Eq. 8, time-shiftable,
    non-interruptible). Pushing a job back T hours in total costs beta * T**2, so each
    extra hour costs beta * ((delay + 1)**2 - delay**2).

    Payment is settled against a baseline: the home is only paid for laundry that was
    originally scheduled in this hour, so pushing an already-delayed job again earns nothing.

    queue      : kWh still to run for the current job, one entry per hour, in order
                 (this hour's new laundry already appended)
    started    : True once part of the job has run; a started job can't be interrupted
    delay      : hours the job has already been pushed back
    incentive  : λ, per kWh of baseline laundry moved out of this hour
    beta       : comfort weight for delaying laundry (bigger = cares more)
    hours_left : hours left in the day after this one; the job must still fit
    native     : laundry kWh originally scheduled in this hour (the baseline)
    max_delay  : most hours a job can be pushed back

    returns (defer, moved_kwh, payable_kwh, dissatisfaction)
      moved_kwh   : kWh taken out of this hour by pushing the job back
      payable_kwh : the part of moved_kwh that was baseline for this hour, the part that gets paid
    """
    if not queue or started or delay >= max_delay or len(queue) > hours_left:
        return False, 0.0, 0.0, 0.0
    moved = queue[0]
    payable = min(moved, native)
    extra = beta * ((delay + 1) ** 2 - delay ** 2)
    if incentive * payable > extra:
        return True, moved, payable, extra
    return False, 0.0, 0.0, 0.0
