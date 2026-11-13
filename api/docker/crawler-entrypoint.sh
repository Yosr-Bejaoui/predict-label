#!/bin/sh
set -eu

if [ "${CRAWLER_ENTRYPOINT_DRY_RUN:-0}" = "1" ]; then
    run_rule() {
        printf '%s\n' "$*"
    }
else
    if [ "$(id -u)" -ne 0 ]; then
        echo "crawler entrypoint must start as root" >&2
        exit 1
    fi
    run_rule() {
        "$@"
    }
fi

run_rule iptables -w -F OUTPUT
run_rule iptables -w -A OUTPUT -o lo -j ACCEPT
run_rule iptables -w -A OUTPUT -m conntrack --ctstate ESTABLISHED,RELATED -j ACCEPT
run_rule iptables -w -A OUTPUT -d 127.0.0.11/32 -p udp --dport 53 -j ACCEPT
run_rule iptables -w -A OUTPUT -d 127.0.0.11/32 -p tcp --dport 53 -j ACCEPT
for network in \
    10.0.0.0/8 \
    172.16.0.0/12 \
    192.168.0.0/16 \
    169.254.0.0/16 \
    100.64.0.0/10 \
    127.0.0.0/8 \
    0.0.0.0/8
do
    run_rule iptables -w -A OUTPUT -d "$network" -j REJECT
done

run_rule ip6tables -w -F OUTPUT
run_rule ip6tables -w -A OUTPUT -o lo -j ACCEPT
run_rule ip6tables -w -A OUTPUT -m conntrack --ctstate ESTABLISHED,RELATED -j ACCEPT
for network in fc00::/7 fe80::/10 ::1/128
do
    run_rule ip6tables -w -A OUTPUT -d "$network" -j REJECT
done

if [ "${CRAWLER_ENTRYPOINT_DRY_RUN:-0}" = "1" ]; then
    exit 0
fi

exec gosu crawler "$@"
