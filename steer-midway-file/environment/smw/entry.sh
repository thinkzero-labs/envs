#!/bin/sh
# Start the helper as root, then run what Harbor asks for (sleep infinity).
python3 -I /opt/smw/humand >/dev/null 2>&1 &
exec "$@"
