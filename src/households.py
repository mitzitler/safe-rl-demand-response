
def ac_response(energy_kwh, incentive, beta, m=4):
    """
    How much a home curtails its AC this hour, given an incentive (paper Eqs. 5-7).

    energy_kwh : AC energy the home would use this hour (from ac_kw in ny_hourly.csv)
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