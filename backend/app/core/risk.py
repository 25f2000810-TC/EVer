"""Deterministic Monte Carlo estimate of battery hard-floor stranding risk."""
import random


def stranding_risk(energy_kwh: float, usable_kwh: float, current_soc_percent: float,
                   hard_floor_soc: float = 0.05, sigma: float = 0.15,
                   samples: int = 500, seed: int = 2601) -> float:
    if usable_kwh <= 0:
        return 1.0
    rng = random.Random(seed)
    available = usable_kwh * (current_soc_percent / 100.0 - hard_floor_soc)
    if available < 0:
        return 1.0
    stranded = sum(energy_kwh * max(0.0, rng.gauss(1.0, sigma)) > available for _ in range(samples))
    return stranded / samples if samples else 1.0
