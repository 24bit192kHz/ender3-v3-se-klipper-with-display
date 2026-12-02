# CI image for the self-hosted runner: every toolchain and Python environment that
# scripts/ci-install.sh would set up on each run, baked in once. Build context = repository root.
FROM ubuntu:22.04
ENV DEBIAN_FRONTEND=noninteractive
RUN echo 'APT::Get::Assume-Yes "true";' > /etc/apt/apt.conf.d/90assume-yes \
 && apt-get update && apt-get install sudo git wget curl xz-utils bzip2 zstd ca-certificates python3 ccache \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /opt
COPY scripts/ci-install.sh scripts/klippy-requirements.txt scripts/tests-requirements.txt /opt/scripts/
RUN ./scripts/ci-install.sh && rm -rf /opt/ci_cache /var/lib/apt/lists/* /root/.cache
# ccache in front of the host, AVR and ARM compilers (most of the MCU builds)
RUN mkdir -p /opt/ccache-bin && for c in gcc cc avr-gcc arm-none-eabi-gcc; do \
      ln -s /usr/bin/ccache /opt/ccache-bin/$c; done
RUN git config --system --add safe.directory '*'
ENV PATH=/opt/ccache-bin:$PATH CCACHE_DIR=/ccache CCACHE_MAXSIZE=5G CCACHE_COMPILERCHECK=content
