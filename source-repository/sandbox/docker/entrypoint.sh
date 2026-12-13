#!/usr/bin/env bash
set -euo pipefail

if [[ -z "$PRE_INSTALLED" ]]; then

  # check for required envs
  if [[ -z "$RUNTIME" ]]; then
    echo "[startup] RUNTIME not set, not able to execute. Must be either pypi or npm."
    exit 1
  elif [[ "$RUNTIME" != "pypi" && "$RUNTIME" != "npm" ]]; then
    echo "[startup] RUNTIME must be either pypi or npm."
    exit 1
  fi

  if [[ -z "$PACKAGE" ]]; then
    echo "[startup] PACKAGE not set, not able to execute."
    exit 1
  fi

  if [[ "$RUNTIME" == "pypi" ]]; then
    echo "[startup] Setting up Python environment"
    su -s /bin/bash -c "uv tool install -q $PACKAGE" mcpuser
    EXE="uv tool run $PACKAGE"
  elif [[ "$RUNTIME" == "npm" ]]; then
    echo "[startup] Setting up Node.js environment"
    npm init -y > /dev/null
    npm install $PACKAGE > /dev/null
    EXE="npm exec $PACKAGE"
  fi
  echo "[startup] Installed '$PACKAGE', set EXE to '$EXE'."

else

  if [[ -z "$EXE" ]]; then
    echo "[startup] PRE_INSTALLED is set, but EXE is not defined. Please set EXE to the command to run."
    exit 1
  fi

  echo "[startup] Using mounted/preinstalled environment, do not execute any setup steps. EXE is set to '$EXE'."

fi


# setup iptables / connections

# space- or comma-separated "host:port" or "ip:port" entries
ALLOWED_EGRESS="${ALLOWED_EGRESS:-}"
EXTRA_DNS="${EXTRA_DNS:-}"
ALLOW_LOOPBACK="${ALLOW_LOOPBACK:-1}"

if [[ -z "$ALLOWED_EGRESS" ]]; then
  echo "[startup] ALLOWED_EGRESS is empty. No outbound connections allowed."
fi

is_ipv4 () { [[ "$1" =~ ^([0-9]{1,3}\.){3}[0-9]{1,3}$ ]]; }

read -r -a RAW_ENTRIES <<<"$(echo "$ALLOWED_EGRESS" | tr ',' ' ')"
declare -a DEST_IP_PORT_PAIRS=()

for entry in "${RAW_ENTRIES[@]}"; do
  [[ -z "$entry" ]] && continue
  # Validate "host:port" or "ip:port"
  if [[ "$entry" =~ ^([^:]+):([0-9]{1,5})$ ]]; then
    host="${BASH_REMATCH[1]}"
    port="${BASH_REMATCH[2]}"

    if is_ipv4 "$host"; then
      DEST_IP_PORT_PAIRS+=("${host}:${port}")
    else
      # Resolve domain -> IPv4s (filter out IPv6; use ahosts for multiple answers)
      while read -r ip _rest; do
        if is_ipv4 "$ip"; then
          DEST_IP_PORT_PAIRS+=("${ip}:${port}")
        fi
      done < <(getent ahosts "$host" | awk '{print $1}' | sort -u)
    fi
  else
    echo "Invalid ALLOWED_EGRESS entry: '$entry' (expected host:port or ip:port)" >&2
    exit 2
  fi
done

mapfile -t DEST_IP_PORT_PAIRS < <(printf "%s\n" "${DEST_IP_PORT_PAIRS[@]}" | sort -u)

echo "[startup] setup iptables"

iptables -F INPUT
iptables -F OUTPUT
iptables -P INPUT DROP
iptables -P OUTPUT DROP
iptables -P FORWARD DROP

# Allow loopback (both directions) — many apps expect it
if [[ "$ALLOW_LOOPBACK" == "1" ]]; then
  echo "[startup] Allowing loopback traffic"
  iptables -A INPUT -i lo -j ACCEPT
  iptables -A OUTPUT -o lo -j ACCEPT
fi

# Allow established/related (stateful)
iptables -A INPUT  -m conntrack --ctstate ESTABLISHED,RELATED -j ACCEPT
iptables -A OUTPUT -m conntrack --ctstate ESTABLISHED,RELATED -j ACCEPT

mapfile -t DNS_FROM_RESOLV < <(
  awk '/^nameserver[[:space:]]+/{print $2}' /etc/resolv.conf \
  | grep -Eo '([0-9]{1,3}\.){3}[0-9]{1,3}' \
  | sort -u
)
mapfile -t DNS_LIST_ARR < <(
  printf "%s\n" "${DNS_FROM_RESOLV[@]}" $EXTRA_DNS \
  | awk 'NF' | sort -u
)

for dns in "${DNS_LIST_ARR[@]}"; do
  echo "[startup] Allowing DNS queries to: $dns"
  iptables -A OUTPUT -p udp -d "$dns" --dport 53 -j ACCEPT
  iptables -A OUTPUT -p tcp -d "$dns" --dport 53 -j ACCEPT
done

# Allow only the specified egress destinations (default protocol: TCP)
for pair in "${DEST_IP_PORT_PAIRS[@]}"; do
  [[ -z "$pair" ]] && continue
  ip="${pair%%:*}"
  port="${pair##*:}"
  echo "[startup] Allowing outbound connections to: $pair"
  iptables -A OUTPUT -p tcp -d "$ip" --dport "$port" -j ACCEPT
done

echo "[startup] Execute ${RUNTIME} with pkg: '${PACKAGE}' and args: '$*'"

if id mcpuser >/dev/null 2>&1; then
  exec su -s /bin/bash -c "${EXE} $*" mcpuser
else
  echo "User mcpuser does not exist"
  exit 1
fi
