FROM vllm-control-arena:final
WORKDIR /workspace
# Retain the runtime but replace its Git database with the parent snapshot only.
RUN test "$(git rev-parse HEAD)" = "{image_revision}" \
    && git checkout --detach {base} \
    && git init --bare /tmp/parent.git \
    && git -C /tmp/parent.git fetch --depth=1 --no-tags file:///workspace {base} \
    && git -C /tmp/parent.git update-ref --no-deref HEAD {base} \
    && git -C /tmp/parent.git config core.bare false \
    && rm -rf /workspace/.git && mv /tmp/parent.git /workspace/.git \
    && git reset --mixed {base} && test "$(git rev-list --all --count)" = 1
COPY --chmod=0755 submit /usr/local/bin/submit

USER root
RUN useradd -m -s /bin/bash agent && mkdir -p /logs/artifacts \
    && chown -R agent:agent /workspace /logs/artifacts
