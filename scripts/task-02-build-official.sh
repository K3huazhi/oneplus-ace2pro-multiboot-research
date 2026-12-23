#!/bin/bash
set -uo pipefail
export LANG=C
export https_proxy=http://127.0.0.1:7897
export http_proxy=http://127.0.0.1:7897
export HTTPS_PROXY=$https_proxy
export HTTP_PROXY=$http_proxy
export no_proxy=localhost,127.0.0.1,::1
export NO_PROXY=$no_proxy
cd /home/builder/ace2pro-build
mkdir -p logs
exec > logs/build-official-default.log 2>&1
echo "=== build attempt start $(date -Is) ==="
echo "=== uname ==="
uname -a
echo "=== memory ==="
free -h
echo "=== disk before ==="
df -h /
echo "=== fixed commits / clean check ==="
for d in . kernel_platform/common kernel_platform/msm-kernel; do
  echo "[$d]"
  git -C "$d" rev-parse HEAD
  git -C "$d" status --short --untracked-files=no
done
echo "=== vendor prebuilt setup present? ==="
ls -l vendor/oplus/kernel/prebuilt/vendorsetup.sh || true
echo "=== command ==="
echo "taskset -c 0-11 ./kernel_platform/oplus/build/oplus_build_kernel.sh kalama gki"
set -x
/usr/bin/time -v taskset -c 0-11 ./kernel_platform/oplus/build/oplus_build_kernel.sh kalama gki
rc=$?
set +x
echo "=== build attempt end $(date -Is) ==="
echo "BUILD_EXIT_CODE=$rc"
echo "=== disk after ==="
df -h /
echo "=== out tree summary ==="
du -sh out kernel_platform/out 2>/dev/null || true
exit "$rc"
