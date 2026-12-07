#!/bin/bash
# Store the Rakazo "Instant alert" webhook URL + key (copied from Rakazo → Status bot → Routines).
set -e
F="$HOME/dev-automation/secrets/rakazo-alert.json"
read -r -p "Webhook URL: " URL
read -r -s -p "Webhook key (hidden): " KEY; echo
/usr/bin/python3 -c 'import json,sys,os;f=sys.argv[1];open(f,"w").write(json.dumps({"url":sys.argv[2],"key":sys.argv[3]}));os.chmod(f,0o600)' "$F" "$URL" "$KEY"
echo "Saved. Sending a test alert..."
cd "$HOME/dev-automation/bin" && /usr/bin/python3 -c 'import devauto_lib as L;print(L.notify_owner("test",[{"id":"test:"+L.iso(),"what":"test alert","title":"Paperclip alerts are connected — no action needed"}]))'
