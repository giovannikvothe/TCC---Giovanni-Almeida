#!/bin/sh
# A WSL client session is required: systemd services alone do not keep WSL alive.
# Single keeper per distribution; exits when the operator stops the service.
exec 9>/run/lock/wifi-token-keepalive.lock
flock -n 9 || exit 0
while systemctl is-active --quiet wifi-token-assistant.service; do
    sleep 5
done
