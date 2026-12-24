#!/bin/bash
# Host-only F2FS offline shrink experiment with f2fs-tools v1.16.0.
# Uses a regular file + a loop device under /home/builder. It never accesses a
# connected phone and never runs resize.f2fs against /data.
set -euo pipefail
export LC_ALL=C

TOOLS=${F2FS_TOOLS:-/home/builder/f2fs-tools-1.16.0/_install/sbin}
LIBS=${F2FS_LIBS:-/home/builder/f2fs-tools-1.16.0/_install/lib}
export LD_LIBRARY_PATH="$LIBS${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"

INITIAL_MIB=${INITIAL_MIB:-1024}
TARGET_MIB=${TARGET_MIB:-768}
DATA_MIB=${DATA_MIB:-400}
LAB=${LAB:-/home/builder/f2fs-shrink-lab-${INITIAL_MIB}-to-${TARGET_MIB}}
IMG=$LAB/f2fs.img
MNT=$LAB/mnt
INITIAL_BYTES=$((INITIAL_MIB * 1024 * 1024))
TARGET_BYTES=$((TARGET_MIB * 1024 * 1024))
TARGET_SECTORS=$((TARGET_MIB * 2048)) # 512-byte sectors for resize.f2fs -t
LOOP=

cleanup() {
  set +e
  mountpoint -q "$MNT" && umount "$MNT"
  [ -n "${LOOP:-}" ] && losetup -d "$LOOP" 2>/dev/null
}
trap cleanup EXIT

modprobe f2fs
rm -rf "$LAB"
mkdir -p "$LAB" "$MNT"
truncate -s "$INITIAL_BYTES" "$IMG"
LOOP=$(losetup --find --show "$IMG")

echo "=== F2FS shrink lab start $(date -Is) ==="
uname -a
echo "initial_mib=$INITIAL_MIB target_mib=$TARGET_MIB data_mib=$DATA_MIB image=$IMG loop=$LOOP"
echo '--- versions ---'
"$TOOLS/mkfs.f2fs" -V 2>&1 | head -1
"$TOOLS/resize.f2fs" -V 2>&1 | head -1

echo '--- mkfs 1.16 ---'
"$TOOLS/mkfs.f2fs" -f -l F2FSSHRINK "$LOOP" 2>&1 | tee "$LAB/mkfs.log" | tail -8

echo '--- mount and write baseline data ---'
mount -t f2fs -o noatime "$LOOP" "$MNT"
printf 'f2fs-shrink-lab-marker-2026-12-24\n' > "$MNT/marker.txt"
dd if=/dev/urandom of="$MNT/payload.bin" bs=1M count="$DATA_MIB" status=none
sync
echo 'marker:'
cat "$MNT/marker.txt"
sha256sum "$MNT/marker.txt" "$MNT/payload.bin" | tee "$LAB/sha-before.txt"
df -B1 -T "$MNT" | tee "$LAB/df-before.txt"
umount "$MNT"

echo '--- offline shrink resize.f2fs -s -t ---'
"$TOOLS/resize.f2fs" -s -t "$TARGET_SECTORS" "$LOOP" > "$LAB/resize.log" 2>&1
echo "resize_exit=$?"
tail -30 "$LAB/resize.log"

echo '--- detach loop, shrink backing file to target, reattach ---'
losetup -d "$LOOP"
truncate -s "$TARGET_BYTES" "$IMG"
LOOP=$(losetup --find --show "$IMG")
echo "new_loop=$LOOP size_sectors=$(blockdev --getsz "$LOOP")"

echo '--- fsck on shrunk image ---'
set +e
"$TOOLS/fsck.f2fs" -f "$LOOP" > "$LAB/fsck-after.log" 2>&1
fsck_rc=$?
set -e
echo "fsck_exit=$fsck_rc"
tail -25 "$LAB/fsck-after.log"

echo '--- mount shrunk image and verify ---'
mount -t f2fs -o noatime "$LOOP" "$MNT"
cat "$MNT/marker.txt"
sha256sum "$MNT/marker.txt" "$MNT/payload.bin" | tee "$LAB/sha-after.txt"
diff -u "$LAB/sha-before.txt" "$LAB/sha-after.txt"
df -B1 -T "$MNT" | tee "$LAB/df-after.txt"
echo '=== F2FS shrink lab passed ==='
