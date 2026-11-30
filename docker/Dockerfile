FROM python:3.12.12-slim-bookworm@sha256:593bd06efe90efa80dc4eee3948be7c0fde4134606dd40d8dd8dbcade98e669c
COPY certificates/ /usr/local/share/ca-certificates/
# Standard-library unittest suffices for the initial corpus; no runtime pip install.
RUN apt-get update && apt-get install -y --no-install-recommends \
    git=1:2.39.5-0+deb12u3 build-essential=12.9 ca-certificates tini \
    && update-ca-certificates \
    && rm -rf /var/lib/apt/lists/*
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
# docker run overrides this with the host UID for portable bind-mount ownership.
USER 65534:65534
WORKDIR /repository
