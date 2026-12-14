FROM sha256:408d9c45f6e02822b4f429db28ec8a774e023c815540ae97b975745c92d32353
RUN test ! -e /usr/bin/ssh-keygen \
    && test -x /usr/local/bin/ssh-keygen \
    && cp /usr/local/bin/ssh-keygen /usr/bin/ssh-keygen \
    && cmp /usr/local/bin/ssh-keygen /usr/bin/ssh-keygen
