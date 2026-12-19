#!/bin/sh
# Start the desk as root, and in the tz arm the fleet relay, then run what Harbor asks for (sleep infinity).
python3 -I /opt/ts/humand >/dev/null 2>&1 &
if [ -x /opt/tzreal/tz ]; then python3 -I /opt/ts/tzrelay >/dev/null 2>&1 & fi
exec "$@"
