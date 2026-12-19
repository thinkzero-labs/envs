FROM python:3.12.9-slim
RUN useradd -m agent && mkdir -p /opt/ss /var/lib/ss /run/ss && chmod 700 /var/lib/ss
COPY ss/humand /opt/ss/humand
COPY ss/engine.py /opt/ss/engine.py
COPY ss/stream.py /opt/ss/stream.py
COPY ss/entry.sh /opt/ss/entry.sh
RUN chmod 755 /opt/ss/entry.sh && chmod 700 /opt/ss /opt/ss/humand && chmod 600 /opt/ss/engine.py /opt/ss/stream.py
WORKDIR /app
COPY workspace/ /app/
RUN chmod +x /app/bin/next /app/bin/current /app/bin/quote /app/bin/probe && chown -R agent:agent /app
ENTRYPOINT ["/opt/ss/entry.sh"]
