# 当前研究状态

> 更新时间：2026-12-27（Asia/Shanghai）  
> 当前阶段：**纯离线推进；手机由用户恢复后不再操作。Task11 已完成官方 vendor 模块导入 CRC 对照，结果与 Task08 内核 KMI 完全匹配。**  
> 最新结果：官方 386 个 stock vendor `.ko` 共 23,993 条导入；22,997 条内核导出 CRC 与 Task08 `Module.symvers` 全部一致（0 mismatch），996 条（568符号）为 stock vendor 模块间导入且均有提供者，0 条无法解析。  
> 最小 Test1.1 路线：仅用 `boot-test1.1.img`（201,326,592 B，SHA256 `023c024f…`，OPlus testkey AVB）替换 boot，保留 stock vendor_dlkm/system_dlkm/init_boot/vendor_boot/dtbo/vbmeta；**未真机验证，不代表可启动**。Task09 的完整 vendor_dlkm 重建仍缺94模块/device源码。  
> 边界：不再操作手机；不再使用 `fastboot boot`；任何真机实验需用户重新授权并先备好官方完整恢复。

## 阶段状态

| 阶段 | 状态 | 产物 / 证据 | 结论与缺口 |
| --- | --- | --- | --- |
| Task 00：可行性与设备画像 | 已完成（桌面） | [可行性研究报告](reports/task-00-feasibility.md) | 真机审计确认 Android17 内核与真实 GPT 两个新门槛 |
| Task 01：补丁静态审计 | 已完成 | [静态审计](reports/task-01-kernel-patch-audit.md) | 11 个补丁分类 A/B/C/D |
| Task 02：未修改源码基线构建 | 已完成 | [基线构建报告](reports/task-02-kernel-baseline-build.md) | Full LTO 官方入口退出 0；基线未启用 dm-thin |
| Task 03：dm-thin 启用、P2/P16-0002 适配与主机 lab | 已完成（离线） | [Task 03 报告](reports/task-03-minimal-dmthin-bringup.md)；[补丁与构建证据](reports/task-03-evidence/) | A/B/C 三次 Thin LTO 构建退出 0；主机 dm-thin+F2FS lab 通过；**不可直接用于当前真机** |
| **Task 04：真机只读审计** | **已完成** | [Task 04 审计报告](reports/task-04-device-readonly-audit.md)；[脱敏证据](reports/task-04-evidence/) | Bootloader 实际 orange/已解锁；内核/固件与基线不匹配；GPT 无空闲且 super/userdata 不相邻；**暂停写入** |
| **Task 06：回滚官方 ColorOS16** | **用户已执行回滚** | [Task 06 回滚选项](reports/task-06-rollback-option.md) | 公开 common `f736…`/modules `de571…` 的提交消息对应官方 `PJA110_16.0.3.500(CN01)`；现已为官方 Android16 |
| **Task 07：回滚后只读复核** | **已完成（只读）** | [Task 07 报告](reports/task-07-post-rollback-audit.md)；[证据](reports/task-07-evidence/) | 官方 16.0.3.500 已确认；内核 g6333b0dbc8ed（内部构建 hash）、config 与 Task02 GKI 仅2项差异；root 不在 ADB 会话；/data 约2% used；未重新读取GPT |
| **Task 08：root 级复核 + Full LTO/PGO 重建** | **已完成（离线）** | [Task08 报告](reports/task-08-root-audit-and-full-lto-pgo.md)；[证据](reports/task-08-evidence/) | root uid0/ksu；重读 GPT 与 Task04 完全同几何；metadata57%/data2%；启动链哈希已更换；Full LTO+PGO 构建退出0，439ko，Image 9ba13c8b…；仍需KMI/模块/启动链/布局验证 |
| **Task 09：KMI/ABI 与启动链打包对照** | **已完成（离线）** | [Task09 报告](reports/task-09-kmi-and-boot-chain-audit.md)；[证据](reports/task-09-evidence/) | Module.symvers 导出符号/CRC三套一致；官方386 ko vs Task08 439（缺94、多147），vermagic不一致；init_boot.img 2048B v0空头；需补厂商预置/模块与修复打包，不刷机 |
| **Task 10：Test1 启动失败排错与 boot 重打包** | **离线排错完成；未再操作手机** | [Task10 报告](reports/task-10-test1-boot-postmortem.md)；[证据](reports/task-10-evidence/) | 原 boot-test1 缺 os_version(0)/AVB footer；官方为0x1a0001a2+OEM footer；VAB fastboot boot 后切b，单刷2分区未恢复；重打 Test1.1 `023c024f…`（201MiB，OPlus testkey AVB），未真机验证 |
| **Task 11：官方模块导入 CRC 对照** | **已完成（纯离线）** | [Task11 报告](reports/task-11-official-module-kmi-check.md)；[证据](reports/task-11-evidence/) | 提取官方386 stock .ko；23993条导入中22997内核导出CRC全匹配、0 mismatch；996条/568符号由stock vendor模块间提供；0无法解析；保留stock vendor_dlkm的最小Test1.1路线KMI兼容 |
| **Task 05：源码排查与真实 GPT 布局改造** | **已完成（离线）** | [Task 05 报告](reports/task-05-source-and-layout.md)；[证据与算术](reports/task-05-evidence/) | 公开 OnePlusOSS 仍无 Android17 分支；精确复核参考布局限制；F2FS-tools 1.16 主机离线缩容 1 GiB→768/704/512 MiB 均 rc0/哈希一致；破坏性重建可数值容纳 440 GiB pool，保留现有数据尾部缩容最多约 135 GiB pool；**均不可直接部署** |
| 官方 ColorOS16 / f736 源码对应确认 | **强对应，待重建验证** | [task-07 report](reports/task-07-post-rollback-audit.md) | 版本显示 16.0.3.500、提交消息明确对应 f736/de571；实际内部构建 hash g6333b0dbc8ed 不可直接与公开同步 hash 比较；官方 GKI 配置与 Task02 仅2差异 |
| **离线 Full LTO 里程碑重建** | **下一步（未开始）** | 无 | 基于 f736/30483/de571 + Task03C 补丁，默认 Full LTO；需核对 PGO 配置差异、KMI/模块/启动链，不写机 |
| 回滚后重新只读审计 GPT/启动链 | 未执行（缺 root/恢复环境） | Task04 数据仅回滚前 | 当前 ADB shell uid2000，无 su；需用户授权后重新 root 或进入 TWRP/fastboot 只读环境 |
| 基于真实 GPT 的 thin 布局重新设计 | 仅完成离线算术/主机 shrink 可行性 | [layout-scenarios.txt](reports/task-05-evidence/layout-scenarios.txt)；[f2fs shrink lab](reports/task-05-evidence/f2fs-tools-1.16-provenance.txt) | /data 已被回滚清空，方向A的数据障碍已消失，但 GPT/GPT安装器/恢复验证仍缺；方向B仍需新架构 |
| P16-0005 / P16-0006～0008 | 未开始/不启用 | 无 | 基线不匹配问题不解决前，继续增加补丁不能推进真机可用性 |
| 真机刷入 / 双系统原型 | **未授权、暂停** | 无 | 不刷 Task02/03 的 boot/init_boot/vendor_boot/DTBO/vbmeta/super/vendor_dlkm |

## Task 07 回滚后只读结果（当前设备状态）

- 官方系统：`PJA110_16.0.3.500(CN01)`，Android16/SDK36，构建 `T.d23ed3_153c750_152d292`（2026-01-29），OTA `PJA110_11.H.11_3110_202601292238`，安全补丁 2026-02-01。
- Bootloader：`ro.boot.verifiedbootstate=orange`、`ro.boot.flash.locked=0`（当前一致，不再有移植版伪装冲突）。ADB shell 为 `uid=2000(shell)`，`which su` 无结果、`/data/adb` 访问被拒 → 当前无 root；未尝试 adb root/提权。
- 官方内核：`5.15.180-android13-8-o-01176-g6333b0dbc8ed`，编译于 2025-12-12，clang14.0.7。不是公开 f736 的内部 hash 同值，但公开 common `f736…` 和 modules `de571…` 提交消息均为 `Synchronize code for OnePlus PJA110_16.0.3.500(CN01)`；**Task06 里要求 `/proc/version` 包含 gf736 的验收条件过严，不能作为唯一判据**。强对应仍需 Full LTO 重建/KMI 对照确认。
- 官方 `/proc/config.gz`（6,996 行，gzip SHA256 `ed10b3f4…`）：`DM_THIN_PROVISIONING` 未启用；`DM_DEFAULT_KEY=y`、`DM_CRYPT=y`、`F2FS_FS=y`、`FS_ENCRYPTION_INLINE_CRYPT=y`、`BLK_INLINE_ENCRYPTION=y`、`LTO_CLANG_FULL=y`、`CFI_CLANG=y`、`MODVERSIONS=y`。与 Task02 GKI-only 配置同 6996 行，实质差异仅 `ARCH_SUPPORTS_PGO_CLANG`（官方 y/Task02 n）和 `UNUSED_KSYMS_WHITELIST` 路径；移植版之前的 `OPLUS_FEATURE_SCHED_DDL=y` 差异已消失。
- `/data` 总量 479,124,540 KiB、已用 7,901,324 KiB（2%）、可用 471,092,144 KiB；`/dev/block/dm-69` F2FS inlinecrypt。回滚已清空旧数据（用户需自行确认备份完整），这台手机当前接近全新实验状态。
- 因无 root，回滚后未重读 GPT/启动链；仅确认 `super -> sda6`、`userdata -> sda14`、`metadata -> sda11` 与数据容量同 Task04。**Task04 的 GPT/哈希是回滚前读数，不能当回滚后证明；需在取得 root/恢复环境后重做只读审计。**

## Task 04 已确认事实

### 设备身份与实际内核

- 型号/型号名：**OnePlus PJA110**，设备代号 `OP5943L1`，`ro.boot.hardware=qcom`，`androidboot.prjname="22851"`（`xigua`）。
- 系统：**Android 17 / SDK 37**，显示版本 **`PJA110_17.0.2.301(CN01)`**，构建日期 2026-11-26，安全补丁 **2026-12-01**，增量 `B.3e2f3d0-1859d0c-1859d08`，fingerprint `OnePlus/PJA110/OP5943L1:17/CP2A.260605.016/B.3e2f3d0-1859d0c-1859d08:user/release-keys`。
- 内核：**`5.15.180-android13-8-o-01179-g408877dae2c9`**，`#1 SMP PREEMPT Tue Jun 9 13:04:38 UTC 2026 aarch64`，Clang 14.0.7 / LLD 14.0.7。
- 对比目标基线：Task02/03 固定公开 common `oneplus/sm8550_b_16.0.0_ace_2_pro` 的 `f73647f94c84`（Android16），Task03 版本串 `…-gf73647f94c84-dirty`；实际运行 `g408877dae2c9` 不在公开分支 git 对象中。2026-12-24 检查 OnePlusOSS GitHub 公开分支（common/device/modules）最新均为 `b_16.0.0_*`，无 Android17 分支；GitHub commit 短 SHA 查询返回 422。
- 当前槽位：**`_a`**。
- `adb shell id` 为 **uid=0(root)**，SELinux `Enforcing`，上下文 `u:r:ksu:s0`，`/data/adb/ksu` 存在——设备已有 KernelSU root 环境；本次只读使用它，没有安装/修改 root。

### Bootloader 与验证状态

- `getprop`：`ro.boot.verifiedbootstate=green`、`ro.boot.flash.locked=1`。
- **`/proc/bootconfig`：`androidboot.verifiedbootstate = "orange"`、`androidboot.slot_suffix = "_a"`。**
- 推断：设备实际是 **orange/已解锁**；getprop 的 green/locked 与低层 bootconfig 矛盾，且 root 环境包含完整性伪装模块，不能作为未解锁证据。`ro.oem_unlock_supported=1`。
- 未重启进 fastboot、未运行 unlock 命令；`orange` 来自当前内核 bootconfig。

### 实际内核配置

`/proc/config.gz`（root 可读）显示：

```text
# CONFIG_DM_THIN_PROVISIONING is not set
CONFIG_DM_DEFAULT_KEY=y
CONFIG_DM_CRYPT=y
CONFIG_BLK_DEV_DM=y
CONFIG_F2FS_FS=y
CONFIG_FS_ENCRYPTION=y
CONFIG_FS_ENCRYPTION_INLINE_CRYPT=y
CONFIG_BLK_INLINE_ENCRYPTION=y
CONFIG_BLK_INLINE_ENCRYPTION_FALLBACK=y
CONFIG_LTO_CLANG=y
CONFIG_LTO_CLANG_FULL=y
# CONFIG_LTO_CLANG_THIN is not set
CONFIG_CFI_CLANG=y
CONFIG_MODVERSIONS=y
```

与 Task02 GKI-only 配置同 6996 行，实质差异 3 项：`ARCH_SUPPORTS_PGO_CLANG`（设备 y vs Task02 n）、`OPLUS_FEATURE_SCHED_DDL`（设备 y vs Task02 n）、`UNUSED_KSYMS_WHITELIST` 构建根路径不同。Task03 相对 Task02 的 GKI 配置则新增 dm-thin 三项并切换 Full→Thin LTO。配置接近不消除源码 commit/ABI/vermagic/DTB 对齐风险。

### 真实 GPT（`/dev/block/sda`）

4096-byte LBA；磁盘 990,502,912×512=507,137,490,944 bytes；first usable 6、last usable 123,812,858；primary/backup header 与 entries CRC 均有效，primary 与 backup entries 完全一致。14 个分区，连续无空洞（全表见 [sda-gpt-summary.txt](reports/task-04-evidence/sda-gpt-summary.txt)）：

| idx | 名称 | 起始 LBA | 结束 LBA | 大小 |
| --- | --- | --- | --- | --- |
| 0 | ssd | 6 | 7 | 8,192 B |
| 1 | persist | 8 | 8199 | 32 MiB |
| 2 | misc | 8200 | 8455 | 1 MiB |
| 3 | keystore | 8456 | 8583 | 512 KiB |
| 4 | frp | 8584 | 8711 | 512 KiB |
| 5 | **super** | **8712** | **3,940,871** | **16,106,127,360 B（15 GiB）** |
| 6 | vbmeta_system_a | 3,940,872 | 3,940,887 | 65,536 B |
| 7 | vbmeta_system_b | 3,940,888 | 3,940,903 | 65,536 B |
| 8 | vbmeta_vendor_a | 3,940,904 | 3,940,919 | 65,536 B |
| 9 | vbmeta_vendor_b | 3,940,920 | 3,940,935 | 65,536 B |
| 10 | **metadata** | **3,940,936** | **3,957,319** | **64 MiB** |
| 11 | rawdump | 3,957,320 | 4,022,855 | 256 MiB |
| 12 | splash_odm | 4,022,856 | 4,031,211 | 34,226,176 B |
| 13 | **userdata** | **4,031,212** | **123,812,858** | **490,625,626,112 B（约 456.93 GiB）** |

- `super -> sda6`、`metadata -> sda11`、`userdata -> sda14`；`userdata` 延伸到 last usable LBA，**无未分配尾部空间**。
- `super` 与 `userdata` 之间夹有 7 个分区（idx 6–12）；参考 `storage/thin_a_layout.py` 第 269–270 行明确要求 `se+1==us and ue==last`，本机 `se+1=3,940,872 != us=4,031,212` → `only contiguous super then final userdata replacement is supported` **直接失败**。其返回也声明 `deployable=False, requires_data_recreation=True`。GPT 有 18 个全零空 entry，空 entry 数量不是阻塞。
- 两个可行方向均未执行：从 userdata 尾部缩小以腾出新分区（需 F2FS 缩小与完整备份/恢复，且要改工具/fstab）；或备份重建整个 userdata（现有约 224 GiB 已用，不可直接执行）。`metadata`/`rawdump`/`splash_odm` 不能当作空闲区重用。

### `/data` 与 `/metadata`

- `/data` 挂载自 `/dev/block/dm-17`，F2FS，`inlinecrypt` 等选项；`dm-17` slave 为 `sda14`。`df -k /data`：总量 479,124,540 KiB，已用 234,494,232 KiB，可用 244,630,308 KiB（约 224 GiB 已用，233 GiB 可用）。
- `/metadata`：`/dev/block/sda11`，F2FS；总量 63,472 KiB，已用 50,412 KiB，可用 13,060 KiB（**80% 已用**）。
- `/vendor/etc/fstab.qcom`：`fileencryption=aes-256-xts:aes-256-cts:v2+inlinecrypt_optimized+wrappedkey_v0`；`keydirectory=/metadata/vold/metadata_encryption`；`metadata_encryption=aes-256-xts:wrappedkey_v0`。
- 结论：现有 `metadata` 是加密密钥路径的一部分，不可覆盖；userdata 中约 224 GiB 真实数据在重新分区/重建前必须完整备份。

### active slot `_a` 启动链

- 分区映射：`boot_a -> sde13`、`init_boot_a -> sde32`、`vendor_boot_a -> sde24`、`dtbo_a -> sde17`、`recovery_a -> sde28`、`vbmeta_a -> sde16`、`vbmeta_system_a -> sda7`、`vbmeta_vendor_a -> sda9`。
- SHA-256（只读）：`boot_a 8fae1260…`、`init_boot_a 00cc071b…`、`vendor_boot_a f72d30c9…`、`dtbo_a 2b61be62…`、`vbmeta_a f1838601…`、`vbmeta_system_a a3d8f134…`、`vbmeta_vendor_a 783cb955…`；完整值见 [boot-chain-active-slot.txt](reports/task-04-evidence/boot-chain-active-slot.txt)。
- 头信息：`boot_a` ANDROID! v4，`kernel_size=54,123,008`，`ramdisk_size=0`；`init_boot_a` ANDROID! v4，`ramdisk_size=2,863,730`（约 2.86 MB）；`vendor_boot_a` VNDRBOOT；`dtbo_a` DT table magic。
- 对比：Task03C Image 42,269,184 bytes；Task02/03 的 `init_boot.img` 只有 2,048 bytes。**现有打包产物与真机启动链明显不同，不可当可刷镜像。**

## Task 05 离线结果

- **源码**：2026-12-24 23:11:49 +08:00 再次查询 OnePlusOSS 三个 sm8550 公开仓库：分支数 12/19/19，最新均 `b_16.0.0_*`，无 Android17/b_17；`kernel_manifest` `oneplus/sm8550` 仍 `9429a781afe6`。未见匹配 `g408877dae2c9` 的公开来源。证据：[source-availability.txt](reports/task-05-evidence/source-availability.txt)。
- **参考布局**：`storage/thin_a_layout.py` 要求 `se+1==us and ue==last`，本机 `se+1=3,940,872`、`us=4,031,212` → 被拒；返回 `deployable=False, requires_data_recreation=True`。参考 README/PORTING 明确“不能直接刷机”、无损迁移/完整安装流程未覆盖、OnePlus 待贡献。真实 GPT 有 18 个空 entry 够用；阻塞是空间/流程。
- **方向 A（破坏性重建）**：若 super 不扩张，可直接从旧 userdata 起点分配 roles，无需与 super 相邻。示例 440 GiB pool +1 GiB thin_meta+64 MiB metadata2+1 GiB reserve =442.0625 GiB，在456.9307 GiB旧 userdata内可放，余14.8682 GiB；加8 GiB示例 backup 后余6.8682 GiB。**需清空/重建约224 GiB现有数据；super 15 GiB是否足够双系统未知；8 GiB不是现有数据备份。**
- **方向 B（保留数据尾部缩容）**：主机上用自建 f2fs-tools v1.16.0（commit `06c027ab…`）对 1 GiB 普通文件+loop 的 F2FS（400 MiB随机payload）做 `resize.f2fs -s -t`：缩到768/704/512 MiB 三轮 `resize_exit=0`、`fsck_exit=0`、重挂后 marker+payload SHA-256 一致（512 MiB约92% used，仅边界观察）。fsck 有 `Invalid CP CRC offset: 0` / `fixing SIT types` 告警，非零告警清零。真机未运行 resize/fsck；测试未覆盖实际224 GiB、FBE/inlinecrypt、掉电/碎片等。
- **保留数据容量上限**：保留userdata 320 GiB（已用约223.63 GiB→约69.88%）时，经1 MiB对齐+1 GiB thin_meta+64 MiB metadata2+1 GiB reserve后，最大 pool **134.8672 GiB**（无本地backup）；保留384 GiB仅70.8672 GiB；不能同时保留现有数据并照搬440 GiB pool。且保留的stock `/data` 不在thin池，非参考共享空闲空间模型，需新架构/安装器设计。

## 下一步（建议，纯离线；用户已要求手机不再操作）

1. **不操作手机、不再使用 `fastboot boot`**。Test1.1 `boot-test1.1.img`（SHA256 `023c024f…`）仅作为格式修正候选；尚未真机验证，且用的是 OPlus repo testkey（非 OEM key），只可能在 unlocked/orange 状态被接受。
2. **继续修模块/构建输入**：获取 `vendorsetup.sh`/匹配的 device 源码，补齐官方 386 个 `.ko` 中的缺失 94 个并解释多出的 147 个；修复 init_boot 的预置 ramdisk/header 打包（v4，而不是 2048B v0 空头）。
3. **离线验证 Test1.1 / Task08 内核**：先做 KMI/模块 CRC 导入对照，或 QEMU/主机隔离验证；在得到完整官方恢复路径和用户明确授权前不做真机测试。
4. **VAB 教训**：b 槽不是真实回退系统；任何真机测试前必须保证 active a 且完整官方包/救砖工具可用，不能只依赖两个分区回滚。
