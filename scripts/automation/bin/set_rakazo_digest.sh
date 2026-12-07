#!/bin/bash
# Store the Rakazo "Digest (pushed by Mac)" webhook URL + key (copied from Rakazo → Status bot → Routines).
set -e
F="$HOME/dev-automation/secrets/rakazo-digest.json"
read -r -p "Webhook URL: " URL
read -r -s -p "Webhook key (hidden): " KEY; echo
/usr/bin/python3 -c 'import json,sys,os;f=sys.argv[1];open(f,"w").write(json.dumps({"url":sys.argv[2],"key":sys.argv[3]}));os.chmod(f,0o600)' "$F" "$URL" "$KEY"
echo "Saved. The next digest arrives after the 08:05 / 17:55 snapshot."
