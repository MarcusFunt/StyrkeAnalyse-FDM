"""Small, bounded browser-to-runner envelope for a paired research solve."""

from __future__ import annotations

import base64
import binascii
import hashlib
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

TOOLPATH_FLEXURE_OPERATION = "flexure-toolpath-elastic"
TOOLPATH_FLEXURE_REQUEST_MEDIA = "application/vnd.styrkeanalyse.toolpath-flexure-request+json"
TOOLPATH_FLEXURE_OUTPUT_MEDIA = {
    "result.json": "application/vnd.styrkeanalyse.toolpath-flexure-result+json",
    "replay.json": "application/vnd.styrkeanalyse.flexure-replay+json",
}
MAX_TOOLPATH_BYTES = 2 * 1024 * 1024
MAX_PAIRED_REQUEST_BYTES = 6 * 1024 * 1024


class SealedGcode(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    filename: Annotated[str, Field(min_length=1, max_length=255)]
    sha256: Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
    content_base64: Annotated[
        str, Field(min_length=4, max_length=4 * ((MAX_TOOLPATH_BYTES + 2) // 3))
    ]

    def original(self) -> bytes:
        try:
            content = base64.b64decode(self.content_base64, validate=True)
        except (ValueError, binascii.Error) as error:
            raise ValueError("G-code is not valid base64") from error
        if not (0 < len(content) <= MAX_TOOLPATH_BYTES) or b"\x00" in content:
            raise ValueError("each G-code must be a non-empty text file up to 2 MiB")
        if hashlib.sha256(content).hexdigest() != self.sha256:
            raise ValueError("G-code content does not match the declared SHA-256")
        return content

    @model_validator(mode="after")
    def check_file(self) -> SealedGcode:
        # The name is display only. Stages write to fixed names, never to the supplied name.
        if (
            "/" in self.filename
            or "\\" in self.filename
            or any(ord(char) < 32 or ord(char) == 127 for char in self.filename)
            or not self.filename.lower().endswith((".gcode", ".gco"))
        ):
            raise ValueError("expected a safe display name ending in .gcode or .gco")
        self.original()
        return self


class ToolpathJobRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True, allow_inf_nan=False)

    schema_version: Literal[1]
    flat: SealedGcode
    upright: SealedGcode
    material_request_json: Annotated[str, Field(min_length=2, max_length=16 * 1024)]
    voxel_pitch_mm: Literal[0.05, 0.1] = 0.05
    fe_pitch_mm: Literal[0.4, 0.5] = 0.4

    @model_validator(mode="after")
    def check_distinct(self) -> ToolpathJobRequest:
        if self.flat.sha256 == self.upright.sha256:
            raise ValueError("choose different flat and upright G-code files")
        return self


def parse_toolpath_job(raw: bytes) -> ToolpathJobRequest:
    if not raw or len(raw) > MAX_PAIRED_REQUEST_BYTES:
        raise ValueError("paired toolpath request exceeds its size limit")
    return ToolpathJobRequest.model_validate_json(raw)
