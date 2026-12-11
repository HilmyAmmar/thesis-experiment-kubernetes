FROM ubuntu:24.04@sha256:fe81560990fae86dc4743202b2cb4d3df98d0bcf949173cecef15ce1127ef852
RUN apt-get update \
 && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
      netperf=2.7.0-0.1 iperf3=3.16-1build2 \
 && rm -rf /var/lib/apt/lists/*
CMD ["sleep", "infinity"]
