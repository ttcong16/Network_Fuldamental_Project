"""Steady-state reference metrics for the three queue models."""

import math

import numpy as np

from . import experiment as experiments

MAX_CHAIN_STATES = 4000  # enough for rho up to about 0.995 with c = 1
TAIL_TOLERANCE = 1e-15   # probability mass allowed beyond the truncated chain


def erlang_c(arrival_rate, service_rate, servers):
    """Return the M/M/c probability of waiting, C(c, a) (Lecture 3, slide 48).

    Args:
        arrival_rate: lambda in requests per second.
        service_rate: mu of one worker in requests per second.
        servers: number of workers c.

    Returns:
        The probability that an arriving request finds all c workers busy.
    """
    experiments.validate_rates(arrival_rate, service_rate, servers, allow_zero=True)
    a = arrival_rate / service_rate  # offered load in Erlang
    rho = a / servers                # load per worker
    # States 0..c-1 form the head of the normalizing sum.
    # Add the geometric tail for states where all workers are busy.
    head = sum(a ** n / math.factorial(n) for n in range(servers))
    tail = a ** servers / (math.factorial(servers) * (1 - rho))
    return tail / (head + tail)


def metrics_from_wait(arrival_rate, service_rate, servers, wait_prob, wait):
    """Complete the nine reported metrics from P(wait) and the mean wait Tq.

    Little's law gives Nq = lambda Tq and N = lambda T for all three models,
    so the solvers only need to provide P(wait) and Tq.

    Args:
        arrival_rate, service_rate: lambda and mu in requests per second.
        servers: number of workers c.
        wait_prob: probability that an arrival has to queue.
        wait: mean waiting time Tq in seconds.

    Returns:
        A dict keyed by the metric names in config.METRICS.
    """
    service = 1 / service_rate
    return {
        "wait_prob": wait_prob,
        "avg_queue": arrival_rate * wait,
        "avg_wait_s": wait,
        "avg_response_s": wait + service,
        "avg_system": arrival_rate * (wait + service),
        "utilization": arrival_rate / (servers * service_rate),
        "throughput_rps": arrival_rate,
        "throughput_mbps": experiments.throughput_mbps(arrival_rate),
        "avg_service_s": service,
    }


def mmc_metrics(arrival_rate, service_rate, servers):
    """Calculate the M/M/c reference metrics with rates per second (slides 48-50).

    Tq = C(c, a) / (c mu - lambda); the other metrics follow from Little's law.
    """
    wait_prob = erlang_c(arrival_rate, service_rate, servers)
    wait = wait_prob / (servers * service_rate - arrival_rate)
    return metrics_from_wait(arrival_rate, service_rate, servers, wait_prob, wait)


def decay_rate(arrival_rate, service_rate, servers, arrival_model="constant"):
    """Return sigma in (0, 1) with sigma = A*(c mu (1 - sigma)) (Kulkarni, Theorem 7.15).

    A* is the Laplace transform of the interarrival time: exp(-s/lambda) for evenly
    spaced arrivals and lambda/(lambda + s) for Poisson arrivals, where sigma = rho.
    """
    from scipy.optimize import brentq

    experiments.validate_rates(arrival_rate, service_rate, servers)
    rho = arrival_rate / (servers * service_rate)
    if arrival_model == "poisson":
        return rho  # A*(s) = lambda/(lambda + s) gives sigma = rho exactly
    if arrival_model != "constant":
        raise ValueError("arrival_model must be poisson or constant")
    # Solve for t = 1 - sigma. g(t) > 0 near t = 0 when rho < 1 and g(1) < 0.
    gap = lambda t: -t - math.expm1(-t / rho)
    return 1 - brentq(gap, 1e-12, 1.0, xtol=1e-15, rtol=1e-15)


def stationary_distribution(transition):
    """Solve pi P = pi, replacing one redundant equation with sum(pi) = 1."""
    size = len(transition)
    balance = (transition - np.eye(size)).T
    balance[0] = 1
    rhs = np.zeros(size)
    rhs[0] = 1
    pi = np.linalg.solve(balance, rhs)
    if pi[-1] > 1e-12:
        raise ValueError("Markov chain truncated too early")
    return pi


def arrival_epoch_metrics(arrival_rate, service_rate, servers, arrival_model="constant"):
    """Return exact GI/M/c metrics from the Markov chain seen by arrivals.

    Kulkarni (Sec. 7.6.2) analyzes G/M/1 through the number of requests X*_n that
    arrival n finds. With c workers the same chain applies: between two arrivals the
    system is a pure-death process with rate min(n, c) mu. Its stationary law pi gives
    P(wait) = sum_{j>=c} pi_j and Wq = sum_{j>=c} pi_j (j - c + 1) / (c mu).
    Report equations (2.16)-(2.20). The "poisson" option exists for the test that
    checks this chain against Erlang C.
    """
    from scipy.linalg import expm

    # Step 1: sigma fixes the geometric tail, which tells how many states to keep.
    sigma = decay_rate(arrival_rate, service_rate, servers, arrival_model)
    # Above c - 1 the law is geometric with ratio sigma: keep K - c > m, where sigma^m < TAIL_TOLERANCE.
    largest = servers + 1 + (math.ceil(math.log(TAIL_TOLERANCE) / math.log(sigma)) if sigma > 0 else 1)
    if largest > MAX_CHAIN_STATES:
        raise ValueError(f"rho = {arrival_rate / (servers * service_rate):.4f} is too close to 1 "
                         "for the truncated arrival-epoch chain")
    states = np.arange(largest + 1)  # number of requests seen by an arrival: 0..K

    # Step 2: one-step transition matrix of the chain.
    # Generator Q of the pure-death process: n -> n - 1 at rate min(n, c) mu.
    death_rate = np.minimum(states, servers) * service_rate
    generator = np.diag(-death_rate) + np.diag(death_rate[1:], k=-1)
    if arrival_model == "constant":
        between = expm(generator / arrival_rate)  # one fixed gap of 1/lambda
    else:  # E[exp(Q X)] for an exponential gap X with rate lambda
        identity = np.eye(len(states))
        between = arrival_rate * np.linalg.solve(arrival_rate * identity - generator, identity)

    # Seeing j: the arrival joins (j -> j + 1, capped at K), then departures act until the next arrival.
    after_join = np.minimum(states + 1, largest)
    transition = between[after_join]                 # P[j, k], equation (2.16)
    # Step 3: stationary distribution pi.
    pi = stationary_distribution(transition)

    # Step 4: an arrival that sees j >= c waits for j - c + 1 departures at rate c mu.

    busy = states >= servers
    wait_prob = float(pi[busy].sum())
    wait = float((pi[busy] * (states[busy] - servers + 1)).sum()) / (servers * service_rate)
    return {**metrics_from_wait(arrival_rate, service_rate, servers, wait_prob, wait), "sigma": sigma}


def dmc_metrics(arrival_rate, service_rate, servers):
    """Calculate the exact D/M/c reference metrics with rates per second.

    Evenly spaced arrivals (gap 1/lambda) are the "constant" case of the GI/M/c chain.
    """
    return arrival_epoch_metrics(arrival_rate, service_rate, servers, "constant")


def mdc_metrics(arrival_rate, service_rate, servers):
    """M/D/c with a shared FIFO and fixed service time D = 1/mu.

    At most c of the requests present now finish during the next D seconds.
    No new arrival can finish in that interval. Thus the next system size is
    max(X - c, 0) + A, where A is Poisson(lambda D). See van Leeuwaarden,
    Queueing Models for Cable Access Networks, section 2.1, equation (2.1).
    """
    from scipy.stats import poisson

    experiments.validate_rates(arrival_rate, service_rate, servers)
    mean_arrivals = arrival_rate / service_rate
    rho = mean_arrivals / servers

    # The stationary queue tail satisfies P(Q >= k) <= exp(-2 (1-rho) k).
    # Add c slots for jobs in service, then cap only the numerical chain.
    tail_slots = math.ceil(-math.log(TAIL_TOLERANCE) / (2 * (1 - rho)))
    largest = servers + tail_slots
    if largest > MAX_CHAIN_STATES:
        raise ValueError(f"rho = {rho:.4f} is too close to 1 for the M/D/c chain")

    states = np.arange(largest + 1)
    queued = np.maximum(states - servers, 0)
    arrivals = poisson.pmf(states, mean_arrivals)
    transition = np.zeros((largest + 1, largest + 1))
    for n, waiting in enumerate(queued):
        # Start with 'waiting' requests and add 0, 1, 2, ... new arrivals.
        transition[n, waiting:largest] = arrivals[:largest - waiting]
    transition[:, largest] = poisson.sf(largest - queued - 1, mean_arrivals)

    # Poisson arrivals see time averages (PASTA). Little's law gives Tq.
    pi = stationary_distribution(transition)
    wait_prob = float(pi[servers:].sum())
    avg_queue = float(pi @ queued)
    return metrics_from_wait(arrival_rate, service_rate, servers, wait_prob, avg_queue / arrival_rate)


def analytical_point(point):
    """Calculate the theory for one queue at rates expressed per second."""
    solvers = {"poisson": mmc_metrics, "constant": dmc_metrics, "mdc": mdc_metrics}
    theory = solvers[point.model](point.arrival_rate, point.service_rate, point.servers)
    return {**point.metadata(), **theory}


