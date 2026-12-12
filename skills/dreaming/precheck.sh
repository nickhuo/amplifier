#!/bin/sh
# Orca automation precheck for dreaming: exit 0 to run, non-zero to skip this week.
MEMORY=/Users/nickhuo/GitHub/memory

pending=$(git -C "$MEMORY" branch --no-merged main --list 'dream/*')
if [ -n "$pending" ]; then
  echo "skip: earlier dream awaiting review:$pending"
  exit 1
fi
echo "ok: no unmerged dream branches"
