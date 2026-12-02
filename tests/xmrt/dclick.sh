#!/bin/sh
# dclick SOCK X Y: walk there, then two press/release pairs in ONE qmp.py process
cd "$(dirname "$0")/../.."
python3 tools/mouse.py "$1" to "$2" "$3"
python3 tools/qmp.py "$1" "mouse_button 1" "sleep 0.06" "mouse_button 0" "sleep 0.06" "mouse_button 1" "sleep 0.06" "mouse_button 0" "gsleep 0.3"
