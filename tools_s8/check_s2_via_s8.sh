#!/bin/bash
# verify an s2 ctl-macro-v1 certificate through the s8 path: convert, then ctl_check
python3 tools_s8/convert_s2.py "$1" 2>/dev/null > /tmp/s8conv_$$.json && python3 tools_s8/ctl_check.py -q --limit 3000000 /tmp/s8conv_$$.json
