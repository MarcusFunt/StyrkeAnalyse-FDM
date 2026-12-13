import pytest
from fdm_strength.elastic_limit import estimate_elastic_limit, classify_linear_range

def test_example_and_consistent_deflection():
    r=estimate_elastic_limit(10,4,64,1422.2222222222222,reference_peak_strength_mpa=22.5,proportional_fraction=2/3)
    assert r.limit_force_n==pytest.approx(25)
    assert r.limit_deflection_mm==pytest.approx(1.8)
    assert r.limit_strain==pytest.approx(6*4*1.8/64**2)
    assert classify_linear_range(20,r)=="within_estimated_linear_range"
    assert classify_linear_range(30,r)=="outside_estimated_linear_range"

def test_interface_bound_and_geometry_scaling():
    kw=dict(effective_modulus_mpa=2000,reference_peak_strength_mpa=40,proportional_fraction=.54)
    a=estimate_elastic_limit(10,4,64,**kw)
    b=estimate_elastic_limit(10,8,64,**kw)
    assert b.limit_force_n==pytest.approx(a.limit_force_n*4)
    assert b.limit_deflection_mm==pytest.approx(a.limit_deflection_mm/2)
    c=estimate_elastic_limit(10,4,64,**kw,interface_limit_mpa=12)
    assert c.limit_stress_mpa==12
    assert c.limit_force_n<a.limit_force_n

@pytest.mark.parametrize("fraction",[0,1.1,float("nan")])
def test_bad_fractions(fraction):
    with pytest.raises(ValueError):
        estimate_elastic_limit(10,4,64,2000,reference_peak_strength_mpa=40,proportional_fraction=fraction)
