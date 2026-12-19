FROM python:3.12.9-slim
# ARM picks how the three seats can talk: silent (not at all), board (one shared file) or tz (a ThinkZero fleet).
ARG ARM=tz
RUN if [ "$ARM" = tz ]; then pip install -q --no-cache-dir thinkzero==2.3.1; fi
RUN groupadd team && for s in a b c; do useradd -m -G team ag_$s; done \
 && mkdir -p /opt/ts /var/lib/ts /run/ts /team && chmod 700 /var/lib/ts
COPY ss/humand /opt/ts/humand
COPY ss/engine.py /opt/ts/engine.py
COPY ss/stream.py /opt/ts/stream.py
COPY ss/tzrelay /opt/ts/tzrelay
COPY ss/entry.sh /opt/ts/entry.sh
RUN chmod 755 /opt/ts/entry.sh && chmod 700 /opt/ts /opt/ts/humand /opt/ts/tzrelay && chmod 600 /opt/ts/engine.py /opt/ts/stream.py
COPY workspace/ /opt/ws/
COPY arms/ /opt/arms/
RUN sh /opt/arms/setup.sh "$ARM" && rm -rf /opt/ws /opt/arms
ENTRYPOINT ["/opt/ts/entry.sh"]
