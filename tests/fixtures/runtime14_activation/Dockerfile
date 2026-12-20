FROM sha256:a5477160a610aa8dc28ab2563eba3a37dbb3b9ecf065afac30cfae6320b5b42c
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends openssh-server && rm -rf /var/lib/apt/lists/*
ENV container=docker
STOPSIGNAL SIGRTMIN+3
CMD ["/sbin/init"]
