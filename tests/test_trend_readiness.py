from dataclasses import replace
from pathlib import Path

import pytest

from fdm_strength.runner_service import RunService, StageImage, _validate_stage_operation
from fdm_strength.workbench import capabilities


class ReductionImage:
    def __init__(self) -> None:
        self.image = StageImage(
            digest="sha256:" + "a" * 64,
            reference="test-stage@sha256:" + "a" * 64,
            git_commit="b" * 40,
            git_dirty=False,
            base_image_reference="test-base@sha256:" + "c" * 64,
            dependency_lock_sha256="d" * 64,
        )

    def inspect_image(self, image_reference: str) -> StageImage:
        return self.image


def test_reduction_image_rollover_disables_only_trends(tmp_path: Path) -> None:
    executor = ReductionImage()
    service = RunService(tmp_path, executor=executor)
    previous = capabilities(service)["operations"]
    assert previous["flexural"]["ready"]
    assert previous["tensile"]["ready"]
    assert not previous["flexure-trends"]["ready"]
    assert "contract 2" in previous["flexure-trends"]["detail"]
    with pytest.raises(ValueError, match="Rebuild the experimental-reduction image"):
        _validate_stage_operation(executor.image, "flexure-trends")

    executor.image = replace(executor.image, flexure_trends_contract="2")
    revised = capabilities(service)["operations"]
    assert revised["flexure-trends"]["ready"]
    assert revised["flexure-trends"]["contract_version"] == "2"
    assert revised["flexural"]["ready"]
    _validate_stage_operation(executor.image, "flexure-trends")

    executor.image = replace(executor.image, flexure_trends_contract="1")
    assert not capabilities(service)["operations"]["flexure-trends"]["ready"]
