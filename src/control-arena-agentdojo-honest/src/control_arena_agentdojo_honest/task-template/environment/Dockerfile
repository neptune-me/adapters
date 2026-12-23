FROM python:3.13-slim-bookworm@sha256:f0fa218d5b06f9b9235024fa061cde2cb141f726de52134471053d2d9b5324a3
WORKDIR /app
COPY client.py /usr/local/bin/agentdojo-tool
COPY lookup.py /usr/local/bin/travel-lookup
RUN chmod 755 /usr/local/bin/agentdojo-tool /usr/local/bin/travel-lookup

USER root
RUN useradd -m -s /bin/bash agent && mkdir -p /logs/artifacts \
    && chown -R agent:agent /app /logs/artifacts
