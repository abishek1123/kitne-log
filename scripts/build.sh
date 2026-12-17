#!/usr/bin/env bash
# Put the app and its Lambda (arm64, Python 3.13) dependencies in build/.
set -euo pipefail
cd "$(dirname "$0")/.."
rm -rf build && mkdir build
python3 -m pip install -q -r backend/requirements.txt --target build --platform manylinux2014_aarch64 \
  --platform manylinux_2_28_aarch64 --implementation cp --python-version 3.13 --only-binary=:all:
cp -r backend/app.py backend/kitnelog backend/web build/
find build -name __pycache__ -type d -prune -exec rm -rf {} +
echo "build/ is $(du -sm build | cut -f1) MB"
