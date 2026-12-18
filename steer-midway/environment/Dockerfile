FROM python:3.12.9-slim
RUN useradd -m agent && mkdir -p /opt/smw /var/lib/smw /run/smw && chmod 700 /var/lib/smw
COPY smw/humand /opt/smw/humand
COPY smw/entry.sh /opt/smw/entry.sh
RUN chmod 755 /opt/smw/entry.sh && chmod 700 /opt/smw/humand
ENV SMW_ARM=brief
WORKDIR /app
COPY workspace/ /app/
RUN chmod +x /app/bin/checkpoint && chown -R agent:agent /app
ENTRYPOINT ["/opt/smw/entry.sh"]
