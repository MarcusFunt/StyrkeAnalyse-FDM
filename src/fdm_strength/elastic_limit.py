"""Screening estimates for the useful range of linear three-point beam theory.

No default material constants: the caller must explicitly supply a calibrated or
assumed effective proportional limit. This is not a certified allowable load.
"""
from dataclasses import dataclass
import math

@dataclass(frozen=True)
class ElasticLimit:
    rigidity_n_mm2: float
    stiffness_n_mm: float
    limit_stress_mpa: float
    limit_strain: float
    limit_force_n: float
    limit_deflection_mm: float

def estimate_elastic_limit(width_mm: float, depth_mm: float, span_mm: float,
                           effective_modulus_mpa: float, *,
                           reference_peak_strength_mpa: float,
                           proportional_fraction: float,
                           interface_limit_mpa: float | None = None) -> ElasticLimit:
    """Centered 3PB, rectangular gross section and effective homogeneous E.

    proportional_fraction = operational limit stress / reference peak stress.
    Supply a matched orientation/infill/process reference; do not double count
    infill or orientation. An optional independently estimated nominal interface
    limit can further reduce the range, not establish that plasticity occurs.
    """
    args=(width_mm,depth_mm,span_mm,effective_modulus_mpa,
          reference_peak_strength_mpa,proportional_fraction)
    if not all(math.isfinite(x) and x>0 for x in args) or proportional_fraction>1:
        raise ValueError("positive finite parameters and fraction <= 1 required")
    if interface_limit_mpa is not None and (not math.isfinite(interface_limit_mpa) or interface_limit_mpa<=0):
        raise ValueError("positive finite interface limit required")
    b,h,L,E=width_mm,depth_mm,span_mm,effective_modulus_mpa
    EI=E*b*h**3/12
    sigma=reference_peak_strength_mpa*proportional_fraction
    if interface_limit_mpa is not None:
        sigma=min(sigma,interface_limit_mpa)
    k=48*EI/L**3
    F=2*b*h*h*sigma/(3*L)
    return ElasticLimit(EI,k,sigma,sigma/E,F,F/k)

def classify_linear_range(force_n: float, limit: ElasticLimit) -> str:
    """Prediction only; nonlinear response can be plastic, damage or geometric."""
    if not math.isfinite(force_n) or force_n<0:
        raise ValueError("nonnegative finite force required")
    return "within_estimated_linear_range" if force_n<=limit.limit_force_n else "outside_estimated_linear_range"
