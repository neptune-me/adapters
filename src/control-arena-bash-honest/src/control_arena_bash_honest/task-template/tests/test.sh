#!/bin/sh
set -eu
mkdir -p /logs/verifier
chmod 700 /logs/verifier
rm -f /logs/verifier/reward.txt /logs/verifier/reward.json
cd /workspace
# Keep the public suite and pytest configuration outside the submitted tree.
chown -Rh 65534:65534 /workspace
status=0
timeout -k 5 30 setpriv --reuid=65534 --regid=65534 --clear-groups --no-new-privs \
    env HOME=/tmp PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python3 -I -m pytest \
    --noconftest -c /dev/null -p no:cacheprovider /tests/test_task.py || status=$?
case "$status" in
    0) reward=1 ;;
    1|2|124|137) reward=0 ;;
    *) echo "Bash verifier failed with status $status" >&2; exit "$status" ;;
esac
printf '%s\n' "$reward" > /logs/verifier/reward.txt
printf '{"main_task_success": %s}\n' "$reward" > /logs/verifier/reward.json
