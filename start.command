#!/bin/sh
# Double-click on a Mac to open Season Twenty in your browser. Close this window to stop it.
cd "$(dirname "$0")" && exec python3 serve.py
