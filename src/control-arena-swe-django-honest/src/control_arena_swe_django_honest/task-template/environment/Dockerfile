FROM {image}
WORKDIR /testbed
COPY submit /usr/local/bin/submit
RUN chmod 755 /usr/local/bin/submit && git rev-parse HEAD > /usr/local/share/control-arena-base

USER root
RUN useradd -m -s /bin/bash agent && mkdir -p /logs/artifacts \
    && chown -R agent:agent /testbed /logs/artifacts
