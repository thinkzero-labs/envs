#!/bin/sh
# Build the three seats' workspaces for one arm. Each seat owns /team/<seat> and no other seat can read it.
set -eu
ARM="$1"
case "$ARM" in silent|board|tz) ;; *) echo "unknown arm $ARM" >&2; exit 2;; esac
for s in a b c; do
  cp -r /opt/ws "/team/$s"
  cat "/opt/arms/$ARM.md" >> "/team/$s/README.md"
  sed -i "s/{SEAT}/$s/g" "/team/$s/README.md"
  chmod +x /team/$s/bin/next /team/$s/bin/current /team/$s/bin/quote /team/$s/bin/probe /team/$s/bin/team
  chown -R "ag_$s:ag_$s" "/team/$s"
  chmod 700 "/team/$s"
  echo "umask 002" >> "/home/ag_$s/.profile"
done
if [ "$ARM" = board ]; then
  touch /team/board.md && chgrp team /team/board.md && chmod 660 /team/board.md
fi
if [ "$ARM" = tz ]; then
  useradd -m fleet && mkdir -p /home/fleet/work && chown fleet:fleet /home/fleet/work
  mkdir -p /opt/tzreal && mv /usr/local/bin/tz /opt/tzreal/tz
  install -m 755 /opt/arms/tz /usr/local/bin/tz
fi
