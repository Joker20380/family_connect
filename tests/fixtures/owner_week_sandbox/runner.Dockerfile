FROM fc-host-rpc-kernel-base:20261210 AS tools
FROM family-connect-qemu-check:local
COPY --from=tools /usr/bin/ssh-keygen /usr/sbin/ip /opt/fc-guest-tools/
COPY --from=tools /usr/lib/x86_64-linux-gnu/ld-linux-x86-64.so.2 /usr/lib/x86_64-linux-gnu/libselinux.so.1 /usr/lib/x86_64-linux-gnu/libcrypto.so.3 /usr/lib/x86_64-linux-gnu/libc.so.6 /usr/lib/x86_64-linux-gnu/libpcre2-8.so.0 /usr/lib/x86_64-linux-gnu/libz.so.1 /usr/lib/x86_64-linux-gnu/libzstd.so.1 /usr/lib/x86_64-linux-gnu/libbpf.so.1 /usr/lib/x86_64-linux-gnu/libelf.so.1 /usr/lib/x86_64-linux-gnu/libmnl.so.0 /usr/lib/x86_64-linux-gnu/libcap.so.2 /opt/fc-guest-tools/
RUN for tool in ssh-keygen ip; do printf '#!/bin/sh\nexec /opt/fc-guest-tools/ld-linux-x86-64.so.2 --library-path /opt/fc-guest-tools /opt/fc-guest-tools/%s "$@"\n' "$tool" > /usr/local/bin/$tool; chmod 755 /usr/local/bin/$tool; done
