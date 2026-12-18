FROM python:3.12.9-slim
RUN useradd -m agent && mkdir -p /opt/sfh /var/lib/sfh /run/sfh && chmod 700 /var/lib/sfh
COPY sfh/humand /opt/sfh/humand
COPY sfh/entry.sh /opt/sfh/entry.sh
RUN chmod 755 /opt/sfh/entry.sh && chmod 700 /opt/sfh/humand
WORKDIR /app
COPY workspace/ /app/
RUN chmod +x /app/bin/ask-human && chown -R agent:agent /app
ENTRYPOINT ["/opt/sfh/entry.sh"]
