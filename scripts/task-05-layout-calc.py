#!/usr/bin/env python3
"""Task 05: offline capacity arithmetic on the sanitized real-device GPT.

This script only reads reports/task-04-evidence/sda-gpt-summary.txt and prints
scenarios. It does NOT generate writable GPT bytes and does NOT touch a device.
All sizes are bytes; GPT logical block size is 4096 bytes.
"""
from __future__ import annotations

from pathlib import Path

GiB = 1024**3
MiB = 1024**2
BLOCK = 4096
ALIGN_1MIB = MiB // BLOCK  # 256 logical blocks


def parse_gpt_summary(path: Path) -> dict[str, object]:
    scalars: dict[str, str] = {}
    rows: list[dict[str, int | str]] = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if "=" in line:
            k, v = line.split("=", 1)
            scalars[k.strip()] = v.strip()
            continue
        fields = line.split("\t")
        if len(fields) == 7 and fields[0] != "index":
            rows.append(
                {
                    "index": int(fields[0]),
                    "name": fields[1],
                    "first_lba": int(fields[2]),
                    "last_lba": int(fields[3]),
                    "size_bytes": int(fields[4]),
                    "flags": int(fields[6], 16),
                }
            )
    return {
        "logical_block": int(scalars.get("logical_block_size_bytes", "0")),
        "disk_bytes": int(scalars.get("total_disk_bytes", "0")),
        "first_usable": int(scalars.get("first_usable_lba", "0")),
        "last_usable": int(scalars.get("last_usable_lba", "0")),
        "rows": rows,
    }


def lba_range(start: int, size: int) -> tuple[int, int]:
    assert size > 0 and size % BLOCK == 0
    return start, start + size // BLOCK - 1


def fmt_size(size: int) -> str:
    return f"{size} B ({size / GiB:.4f} GiB)"


def main() -> None:
    repo = Path(__file__).resolve().parent.parent
    gpt = parse_gpt_summary(repo / "reports/task-04-evidence/sda-gpt-summary.txt")
    assert gpt["logical_block"] == BLOCK
    rows = gpt["rows"]
    by_name = {r["name"]: r for r in rows}

    print("=== Task 05 offline layout arithmetic (read-only, no deployable GPT) ===")
    print(f"disk_bytes={gpt['disk_bytes']} logical_block={BLOCK}")
    print(f"first_usable={gpt['first_usable']} last_usable={gpt['last_usable']} entries={len(rows)}")

    # Verify the observed partition table is contiguous from first to last usable.
    ordered = sorted(rows, key=lambda r: r["first_lba"])
    prev = int(gpt["first_usable"]) - 1
    for row in ordered:
        assert row["first_lba"] == prev + 1, f"gap/overlap before {row['name']}"
        prev = int(row["last_lba"])
    assert prev == int(gpt["last_usable"])
    print("observed_gpt=contiguous_full_coverage(no_free_unallocated_range)")
    print("gpt_unused_entries=18 (from Task04 raw GPT parse; not encoded in sanitized TSV)")

    super_ = by_name["super"]
    userdata = by_name["userdata"]
    se = int(super_["last_lba"])
    us = int(userdata["first_lba"])
    ue = int(userdata["last_lba"])
    ubytes = int(userdata["size_bytes"])
    print(f"super_lba={super_['first_lba']}..{se} ({fmt_size(int(super_['size_bytes']))})")
    print(f"userdata_lba={us}..{ue} ({fmt_size(ubytes)})")
    print(f"between_super_and_userdata={[r['name'] for r in ordered if int(r['first_lba']) > se and int(r['last_lba']) < us]}")
    print(f"reference_condition(se+1==us and ue==last)={se + 1 == us and ue == int(gpt['last_usable'])}")
    print(f"  se+1={se + 1} us={us} difference_lbas={us - (se + 1)}")

    print("\n--- Scenario A: destructive rebuild, super unchanged, old userdata extent reused ---")
    print("# This is arithmetic for a possible future redesign. It requires wiping/recreating")
    print("# userdata and does not preserve the current 224 GiB of data. Not deployable.")
    fixed_pool = 440 * GiB
    fixed_meta = 1 * GiB
    fixed_metadata2 = 64 * MiB
    fixed_reserve = 1 * GiB
    for backup_gib in (0, 8):
        backup = backup_gib * GiB
        total = fixed_pool + fixed_meta + backup + fixed_metadata2 + fixed_reserve
        remain = ubytes - total
        print(f"variant: pool=440 GiB, thin_meta=1 GiB, metadata2=64 MiB, backup={backup_gib} GiB, reserve=1 GiB")
        print(f"  roles_total={fmt_size(total)} unused_tail={fmt_size(remain)} fits={remain >= 0}")
        if remain < 0:
            continue
        cursor = us
        for name, amt in (
            ("multios_pool_data", fixed_pool),
            ("multios_thin_meta", fixed_meta),
            ("multios_backup", backup),
            ("metadata2", fixed_metadata2),
            ("unused_tail_reserve", fixed_reserve),
        ):
            if not amt:
                continue
            start, end = lba_range(cursor, amt)
            print(f"  {name:20s} lba={start}..{end} bytes={amt}")
            cursor = end + 1
        print(f"  roles_end_exclusive_lba={cursor} unused_until={ue + 1} unused_lbas={ue + 1 - cursor}")
        print("  note: pool_data starts at existing us (4 KiB aligned); add up to 20 LBA")
        print("        padding if a 1 MiB-aligned pool start is required by the future installer.")

    print("\n--- Scenario B: tail carve while retaining existing userdata prefix ---")
    print("# Retain the current F2FS at userdata start with a smaller target; add new roles")
    print("# after the new userdata end. Requires offline F2FS shrink (host lab only so far),")
    print("# full backup, and a new installer/profile design. A remains outside the pool unless")
    print("# separately migrated, so this does not yet give the reference shared-free-space model.")
    used_bytes = 234_494_232 * 1024  # df -k /data used (Task04); binary KiB
    print(f"current_data_used_bytes={used_bytes} ({used_bytes / GiB:.4f} GiB)")
    print("assumed fixed roles: thin_meta=1 GiB, metadata2=64 MiB, tail_reserve=1 GiB, backup=external(0)")
    print("retained_GiB  target_used_ratio  shrink_pct  pool_after_roles_GiB  pool_bytes  pool_LBA")
    for retained_gib in (300, 320, 384, 400, 440):
        retained = retained_gib * GiB
        if retained % BLOCK or retained > ubytes:
            continue
        new_userdata_end = us + retained // BLOCK - 1
        raw_cursor = new_userdata_end + 1
        pool_start = ((raw_cursor + ALIGN_1MIB - 1) // ALIGN_1MIB) * ALIGN_1MIB
        padding_lbas = pool_start - raw_cursor
        remaining_from_pool_start = (ue + 1 - pool_start) * BLOCK
        other_fixed = fixed_meta + fixed_metadata2 + fixed_reserve
        pool_max = ((remaining_from_pool_start - other_fixed) // MiB) * MiB
        assert pool_max > 0
        freed = ubytes - retained
        shrink_pct = freed * 100 / ubytes
        used_ratio = used_bytes * 100 / retained
        print(
            f"{retained_gib:12d}  {used_ratio:16.2f}%  {shrink_pct:8.2f}%  "
            f"{pool_max / GiB:18.4f}  {pool_max:11d}  {pool_start}..{pool_start + pool_max // BLOCK - 1}"
        )
        print(
            f"  userdata_new_end_lba={new_userdata_end} pad_lbas_to_1MiB={padding_lbas} "
            f"pool_bytes_if_8GiB_local_backup={(pool_max - 8 * GiB):d}"
        )
        # Show role order for the maximum no-local-backup variant.
        cursor = pool_start
        for name, amt in (
            ("multios_pool_data", pool_max),
            ("multios_thin_meta", fixed_meta),
            ("metadata2", fixed_metadata2),
            ("unused_tail_reserve", fixed_reserve),
        ):
            s, e = lba_range(cursor, amt)
            print(f"    {name:20s} lba={s}..{e} bytes={amt}")
            cursor = e + 1
        print(f"    roles_end_exclusive_lba={cursor} old_usable_end_exclusive={ue + 1}")

    print("\n=== notes ===")
    print("- F2FS shrink target and role placement are proposals requiring independent review;")
    print("  no GPT bytes or on-device write commands are produced here.")
    print("- A backup=8 GiB is illustrative only; the reference does not make backup sizing implicit.")
    print("- The actual 1 MiB alignment policy for dm-thin data must be confirmed by the installer.")


if __name__ == "__main__":
    main()
