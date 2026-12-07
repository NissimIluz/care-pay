#!/bin/bash
cd "$(dirname "$0")" || exit 1
if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3.12 or newer is required."
  read -r -p "Press Enter to close..."
  exit 1
fi
python3 start.py "$@"
status=$?
if [ "$status" -ne 0 ]; then
  echo
  echo "CarePay did not start."
  read -r -p "Press Enter to close..."
fi
exit "$status"
