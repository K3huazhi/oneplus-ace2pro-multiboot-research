#!/bin/bash
# Isolated dm-thin + F2FS host lab. Uses only regular files under /home/builder/dmthin-lab
# and loop devices allocated for this lab. Never touches block devices of a phone.
set -euo pipefail
export LC_ALL=C
LAB=/home/builder/dmthin-lab
A_DEV=/dev/mapper/thinlab-a
B_DEV=/dev/mapper/thinlab-b
POOL_DEV=/dev/mapper/thinlab-pool
MNT_A=$LAB/mnt-a
MNT_B=$LAB/mnt-b

cleanup() {
  set +e
  umount "$MNT_A" 2>/dev/null
  umount "$MNT_B" 2>/dev/null
  dmsetup remove thinlab-a 2>/dev/null
  dmsetup remove thinlab-b 2>/dev/null
  dmsetup remove thinlab-pool 2>/dev/null
  [ -n "${LOOP_META:-}" ] && losetup -d "$LOOP_META" 2>/dev/null
  [ -n "${LOOP_DATA:-}" ] && losetup -d "$LOOP_DATA" 2>/dev/null
}
trap cleanup EXIT

echo "=== host dm-thin/F2FS lab start $(date -Is) ==="
uname -a
modprobe dm_thin_pool
modprobe f2fs
rm -rf "$LAB"
mkdir -p "$LAB" "$MNT_A" "$MNT_B"
META="$LAB/meta.img"
DATA="$LAB/data.img"
truncate -s 64M "$META"
truncate -s 512M "$DATA"
LOOP_META=$(losetup --find --show "$META")
LOOP_DATA=$(losetup --find --show "$DATA")
DATA_SECTORS=$(blockdev --getsz "$LOOP_DATA")
echo "meta_loop=$LOOP_META data_loop=$LOOP_DATA data_sectors=$DATA_SECTORS"
echo "=== create dm-thin pool ==="
dmsetup create thinlab-pool --table "0 $DATA_SECTORS thin-pool $LOOP_META $LOOP_DATA 2048 0 1 error_if_no_space"
dmsetup message thinlab-pool 0 "create_thin 1"
dmsetup message thinlab-pool 0 "create_thin 2"
dmsetup create thinlab-a --table "0 $DATA_SECTORS thin $POOL_DEV 1"
dmsetup create thinlab-b --table "0 $DATA_SECTORS thin $POOL_DEV 2"
dmsetup status thinlab-pool | tee "$LAB/status-initial.txt"
echo "=== mkfs f2fs both thin volumes ==="
mkfs.f2fs -f -l THINLAB_A "$A_DEV" 2>&1 | tee "$LAB/mkfs-a.log" | tail -5
mkfs.f2fs -f -l THINLAB_B "$B_DEV" 2>&1 | tee "$LAB/mkfs-b.log" | tail -5
sync
echo "=== mount both and write independent data ==="
mount -t f2fs -o noatime "$A_DEV" "$MNT_A"
mount -t f2fs -o noatime "$B_DEV" "$MNT_B"
printf 'A-only-marker-2026-12-24\n' > "$MNT_A/marker.txt"
printf 'B-only-marker-2026-12-24\n' > "$MNT_B/marker.txt"
dd if=/dev/urandom of="$MNT_A/a.bin" bs=1M count=128 status=none
dd if=/dev/urandom of="$MNT_B/b.bin" bs=1M count=128 status=none
sync
echo "--- markers/checksums mounted A/B ---"
cat "$MNT_A/marker.txt"; cat "$MNT_B/marker.txt"
sha256sum "$MNT_A/a.bin" "$MNT_B/b.bin" | tee "$LAB/sha-mount1.txt"
sha256sum "$MNT_A/a.bin" "$MNT_B/b.bin" | awk '{print $1}' > "$LAB/hashes-mount1.txt"
echo "--- df both ---"
df -B1 -T "$MNT_A" "$MNT_B" | tee "$LAB/df-mount1.txt"
echo "--- pool status after data ---"
dmsetup status thinlab-pool | tee "$LAB/status-populated.txt"
echo "=== remount test B then A ==="
umount "$MNT_B"
mount -t f2fs -o noatime "$B_DEV" "$MNT_B"
cat "$MNT_B/marker.txt"
sha256sum "$MNT_B/b.bin" | awk '{print $1}' > "$LAB/b-remount.sha"
sed -n '2p' "$LAB/hashes-mount1.txt" | diff -u - "$LAB/b-remount.sha"
umount "$MNT_A"
mount -t f2fs -o noatime "$A_DEV" "$MNT_A"
cat "$MNT_A/marker.txt"
echo "=== clean unmount and thin_check cold metadata ==="
umount "$MNT_A"
umount "$MNT_B"
dmsetup remove thinlab-a
dmsetup remove thinlab-b
dmsetup remove thinlab-pool
thin_check "$LOOP_META" 2>&1 | tee "$LAB/thin-check-1.txt"
echo "=== cold re-create pool and both thin volumes ==="
dmsetup create thinlab-pool --table "0 $DATA_SECTORS thin-pool $LOOP_META $LOOP_DATA 2048 0 1 error_if_no_space"
dmsetup create thinlab-a --table "0 $DATA_SECTORS thin $POOL_DEV 1"
dmsetup create thinlab-b --table "0 $DATA_SECTORS thin $POOL_DEV 2"
mount -t f2fs -o noatime "$A_DEV" "$MNT_A"
mount -t f2fs -o noatime "$B_DEV" "$MNT_B"
echo "--- markers/checksums after cold reattach ---"
cat "$MNT_A/marker.txt"; cat "$MNT_B/marker.txt"
sha256sum "$MNT_A/a.bin" "$MNT_B/b.bin" | tee "$LAB/sha-cold.txt"
sha256sum "$MNT_A/a.bin" "$MNT_B/b.bin" | awk '{print $1}' > "$LAB/hashes-cold.txt"
diff -u "$LAB/hashes-mount1.txt" "$LAB/hashes-cold.txt"
echo "--- pool status after cold reattach ---"
dmsetup status thinlab-pool | tee "$LAB/status-cold.txt"
echo "=== all host-lab checks passed ==="
