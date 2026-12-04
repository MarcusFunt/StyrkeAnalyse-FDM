# Optional pinned research stage. It is not needed for data acquisition or analysis.
ARG FDM_BASE_IMAGE=python:3.12-slim-bookworm@sha256:392307d22300de8b5986851a12d9176dfc0fc073e65bf6523ebd7dcbeb23564e
FROM ${FDM_BASE_IMAGE}

ARG FDM_BASE_IMAGE
ARG FDM_DEPENDENCY_LOCK_SHA256
ARG GIT_COMMIT=unknown
ARG GIT_DIRTY=unknown

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    GIT_OPTIONAL_LOCKS=0 \
    PYTHONPATH=/app/src \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    PATH=/opt/venv/bin:${PATH}
WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates git calculix-ccx \
    && rm -rf /var/lib/apt/lists/* \
    && git init /opt/volco \
    && git -C /opt/volco fetch --depth 1 https://github.com/FullControlXYZ/volco.git 0ea1398a824a5b67df91a4af3bf8775de10fcfbd \
    && git -C /opt/volco checkout --detach FETCH_HEAD \
    && test "$(git -C /opt/volco rev-parse HEAD)" = "0ea1398a824a5b67df91a4af3bf8775de10fcfbd" \
    && git config --system --add safe.directory /opt/volco \
    && groupadd --system --gid 10001 stage \
    && useradd --uid 10001 --gid stage --home-dir /app --no-create-home --shell /usr/sbin/nologin stage \
    && mkdir -p /work \
    && chown stage:stage /work

COPY --from=ghcr.io/astral-sh/uv:0.12.15@sha256:62f8c047d0a0e9ece6b53fc63df902585a67a47a7f318ddec4a37db586edc8e3 /uv /bin/
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --only-group toolpath-flexure --no-install-project \
    && test -n "${FDM_DEPENDENCY_LOCK_SHA256}" \
    && test "$(sha256sum uv.lock | cut -d ' ' -f 1)" = "${FDM_DEPENDENCY_LOCK_SHA256}"

COPY src/fdm_strength/ /app/src/fdm_strength/
COPY scripts/reconstruct_volco_coupon.py scripts/solve_orca_toolpath_pair.py /app/scripts/
LABEL org.opencontainers.image.revision=${GIT_COMMIT} \
      fdm.git.commit=${GIT_COMMIT} \
      fdm.git.dirty=${GIT_DIRTY} \
      fdm.base-image.reference=${FDM_BASE_IMAGE} \
      fdm.dependency-lock.sha256=${FDM_DEPENDENCY_LOCK_SHA256}
USER stage
WORKDIR /work
CMD ["python", "-m", "fdm_strength.toolpath_flexure_stage"]
