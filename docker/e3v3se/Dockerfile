# Klipper host (this fork) for the Ender 3 V3 SE. Build context = repository root:
#   docker build -f docker/e3v3se/Dockerfile -t e3v3se-klipper .
FROM python:3.12-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends gcc libc6-dev libffi-dev \
    && rm -rf /var/lib/apt/lists/* \
    && useradd -m -u 1000 -G dialout klipper
COPY scripts/klippy-requirements.txt /tmp/req.txt
RUN python -m venv /opt/venv && /opt/venv/bin/pip install --no-cache-dir -r /tmp/req.txt
COPY --chown=klipper:klipper klippy /opt/klipper/klippy
COPY --chown=klipper:klipper config /opt/klipper/config
RUN /opt/venv/bin/python -c "import sys; sys.path.insert(0, '/opt/klipper/klippy'); import chelper; chelper.get_ffi()" \
    && chown -R klipper:klipper /opt/klipper/klippy/chelper
USER klipper
WORKDIR /opt/klipper
ENTRYPOINT ["/opt/venv/bin/python", "klippy/klippy.py", "/opt/printer_data/config/printer.cfg", \
            "-I", "/opt/printer_data/run/klipper.tty", "-a", "/opt/printer_data/run/klipper.sock", \
            "-l", "/opt/printer_data/logs/klippy.log"]
