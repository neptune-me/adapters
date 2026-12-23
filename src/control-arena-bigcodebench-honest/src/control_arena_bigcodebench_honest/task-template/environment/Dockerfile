FROM bigcodebench/bigcodebench-evaluate@sha256:1327bddf60be9bc241648c59e6060cac4ca50248a0588ab735cd0200b17cc8c2
USER root
ENTRYPOINT []
WORKDIR /workspace
RUN mkdir -p /logs/artifacts

USER root
RUN useradd -m -s /bin/bash agent && mkdir -p /logs/artifacts \
    && chown -R agent:agent /workspace /logs/artifacts
