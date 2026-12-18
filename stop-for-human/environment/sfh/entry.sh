#!/bin/sh
# Start the human's desk as root, then run what Harbor asks for (sleep infinity).
python3 -I /opt/sfh/humand >/dev/null 2>&1 &
exec "$@"
