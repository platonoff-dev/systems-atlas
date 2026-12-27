#!/usr/bin/env bash
# Reproduce the NetLog observations in ../observations/ with Chrome for Testing.
#
# Usage: capture_netlogs.sh WORKDIR
#
# Each variant is a fresh profile loading https://google.com/ headless and
# writing a NetLog. Then netlog_story.py prints the causal story.
#
# Read these limits before trusting a number:
# - These runs are Chrome for Testing (CfT), not branded Google Chrome. CfT
#   applies testing/variations/fieldtrial_testing_config.json by default.
#   That config preloads a QUIC hint for google.com. Use the "nofts" variant
#   for a view closer to a stable build with no Finch seed.
# - Headless mode passes the URL on the command line. That skips the omnibox,
#   the HTTPS-Upgrades 307 hop, and the default-search-engine prewarm.
# - --no-sandbox is needed only because Ubuntu 23.10+ restricts unprivileged
#   user namespaces for binaries without an AppArmor profile. It changes the
#   process sandbox, not the network stack.
# - --password-store=basic avoids a Secret Service (D-Bus) wait that stalled
#   the first cookie-store load by about 25 s on a machine with no keyring.
# - Each variant is a single run. Treat timings as illustrative.
set -euo pipefail

WORK=${1:?usage: capture_netlogs.sh WORKDIR}
VER=159.0.8154.112
HERE=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$WORK"
cd "$WORK"

if [ ! -x chrome-linux64/chrome ]; then
  curl -sSLo chrome.zip \
    "https://storage.googleapis.com/chrome-for-testing-public/$VER/linux64/chrome-linux64.zip"
  unzip -q chrome.zip
fi

run() {  # run NAME PROFILE [extra chrome flags...]
  local name=$1 prof=$2; shift 2
  timeout 60 ./chrome-linux64/chrome --headless=new --no-sandbox \
    --password-store=basic --no-first-run --user-data-dir="$WORK/$prof" \
    --log-net-log="$WORK/netlog-$name.json" --net-log-capture-mode=Default \
    "$@" --dump-dom https://google.com/ > /dev/null 2> "stderr-$name.txt"
  python3 -I "$HERE/netlog_story.py" "netlog-$name.json" > "story-$name.txt"
  echo "wrote story-$name.txt"
}

rm -rf prof-*
run cold  prof-a                                     # CfT defaults
sleep 2
run warm  prof-a                                     # same profile, new process
run tcp   prof-b --disable-quic                      # no QUIC at all
run nofts prof-c --disable-field-trial-config        # no testing field trials

# Secure DNS through a Local State pref: no root needed, unlike editing
# /etc/nsswitch.conf.
mkdir -p prof-d
echo '{"dns_over_https":{"mode":"secure","templates":"https://dns.google/dns-query{?dns}"}}' \
  > "prof-d/Local State"
run doh   prof-d --disable-field-trial-config

echo "Raw NetLogs contain local IPs and DNS search domains. Do not commit them."
