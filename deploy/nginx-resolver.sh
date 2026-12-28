#!/bin/sh
set -eu

NAMESERVER=$(awk '/^nameserver[[:space:]]+/ {print $2; exit}' /etc/resolv.conf 2>/dev/null || true)
if [ -z "$NAMESERVER" ]; then
    NAMESERVER="127.0.0.11"
fi

case "$NAMESERVER" in
    *:*)
        echo "resolver [$NAMESERVER] valid=10s ipv6=off;" > /tmp/nginx-resolver.conf
        ;;
    *)
        echo "resolver $NAMESERVER valid=10s ipv6=off;" > /tmp/nginx-resolver.conf
        ;;
esac
