FROM family-connect-setup-vm:local AS kernel
FROM fc-ha-prepared-owner:hppl5ohr AS dependencies
FROM fc-mesh-composition:20261205-1334
USER root
COPY --from=kernel /boot /boot
COPY --from=kernel /lib/modules /usr/lib/modules
COPY --from=dependencies /usr/local/lib/python3.13/site-packages/cryptography /usr/lib/python3/dist-packages/cryptography
COPY --from=dependencies /usr/local/lib/python3.13/site-packages/cryptography-46.0.7.dist-info /usr/lib/python3/dist-packages/cryptography-46.0.7.dist-info
RUN rm -rf /usr/lib/python3/dist-packages/cryptography-46.0.5.dist-info && \
    rm -f /etc/ssh/ssh_host_* && truncate -s 0 /etc/machine-id && \
    mkdir -p /etc/systemd/system && \
    ln -sf /dev/null /etc/systemd/system/ssh.service && \
    ln -sf /dev/null /etc/systemd/system/ssh.socket && \
    ln -sf /lib/systemd/system/multi-user.target /etc/systemd/system/default.target && \
    /usr/bin/python3 -c 'import cryptography,importlib.metadata as m; assert cryptography.__version__==m.version("cryptography")=="46.0.7"'
CMD ["/sbin/init"]
