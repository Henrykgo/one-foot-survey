#!/bin/bash
# Double-click me: rebuilds the results page from the newest survey CSV and publishes it.
cd "$(dirname "$0")" || exit 1
python3 scripts/update_site.py
echo
read -n 1 -s -r -p "Press any key to close this window."
