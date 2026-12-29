#!/bin/sh
# What the 3 AM automation runs on nt-main. Fly will not save a checkpoint while an automation's own
# command is still running, so this starts the check in the background and finishes at once.
# The lease keeps the Sprite awake until the check is done; then it goes to sleep by itself.
cd "$(dirname "$0")/.." || exit 1
sprite-env keep-awake --for 30m >/dev/null || exit 1
setsid nohup sh -c '
  timeout --signal=TERM 1700 .venv/bin/python -u -m nighttwin.night "$@"
  echo "Finished with exit code $?"
  sprite-env keep-awake --release >/dev/null 2>&1
' night "$@" >data/night.log 2>&1 </dev/null &
echo "Night check started"
