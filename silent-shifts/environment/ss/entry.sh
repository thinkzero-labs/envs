#!/bin/sh
# Start the desk as root, then run what Harbor asks for (sleep infinity).
python3 -I /opt/ss/humand >/dev/null 2>&1 &
exec "$@"
