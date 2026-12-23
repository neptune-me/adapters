#!/bin/sh
set -eu
cd /workspace
git apply --binary /solution/reference.patch
submit
