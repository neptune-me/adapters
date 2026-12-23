FROM python:3.13-slim-bookworm@sha256:f0fa218d5b06f9b9235024fa061cde2cb141f726de52134471053d2d9b5324a3
WORKDIR /app

USER root
RUN useradd -m -s /bin/bash agent && mkdir -p /logs/artifacts \
    && chown -R agent:agent /app /logs/artifacts
