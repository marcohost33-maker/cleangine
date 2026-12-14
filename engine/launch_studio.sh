#!/bin/sh
set -eu
cd "$(dirname "$0")"
exec python3 -ESsB a17_studio.py
