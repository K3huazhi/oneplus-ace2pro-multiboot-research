# 当前研究状态

> 更新时间：2026-12-24 晚间（Asia/Shanghai）  
> 当前阶段：**Task 04 真机只读审计已完成；Task 05（匹配源码排查 + 真实 GPT 布局改造研究）进行中；暂停真机写入，不刷入 Task 02/03 产物。**  
> 当前阻塞：实际设备为 Android 17 内核 `g408877dae2c9`，现有公开基线和 Task03 产物在 Android 16 分支 `f736…`；真实 GPT 不满足参考布局前提。  
> 边界：没有解锁、刷机、清数据、重启到 fastboot 或修改设备分区/文件；目标新镜像从未启动；FBE/inline crypto 运行时仍未验证。

## 阶段状态

| 阶段 | 状态 | 产物 / 证据 | 结论与缺口 |
| --- | --- | --- | --- |
| Task 00：可行性与设备画像 | 已完成（桌面） | [可行性研究报告](reports/task-00-feasibility.md) | 真机审计确认 Android17 内核与真实 GPT 两个新门槛 |
| Task 01：补丁静态审计 | 已完成 | [静态审计](reports/task-01-kernel-patch-audit.md) | 11 个补丁分类 A/B/C/D |
| Task 02：未修改源码基线构建 | 已完成 | [基线构建报告](reports/task-02-kernel-baseline-build.md) | Full LTO 官方入口退出 0；基线未启用 dm-thin |
| Task 03：dm-thin 启用、P2/P16-0002 适配与主机 lab | 已完成（离线） | [Task 03 报告](reports/task-03-minimal-dmthin-bringup.md)；[补丁与构建证据](reports/task-03-evidence/) | A/B/C 三次 Thin LTO 构建退出 0；主机 dm-thin+F2FS lab 通过；**不可直接用于当前真机** |
| **Task 04：真机只读审计** | **已完成** | [Task 04 审计报告](reports/task-04-device-readonly-audit.md)；[脱敏证据](reports/task-04-evidence/) | Bootloader 实际 orange/已解锁；内核/固件与基线不匹配；GPT 无空闲且 super/userdata 不相邻；**暂停写入** |
| **Task 05：源码排查与真实 GPT 布局改造** | **进行中（离线）** | [工作记录](reports/task-05-source-and-layout.md) | 公开 OnePlusOSS GitHub 暂未见 Android17 分支；正在验证 f2fs-tools 1.16 离线 shrink，并分析破坏性重建 vs 保留数据尾部缩容两方向；不写机 |
| 匹配 Android17 内核源码重建 | **阻塞/待 Task05 查证** | 无 | 需取得实际 `g408877dae2c9` 对应源码或确认 OnePlus 更新公开分支 |
| Full LTO 里程碑重建（仅当匹配源可用） | 未开始 | 无 | 当前 Task03 仅 Thin LTO；设备实际 Full LTO |
| 基于真实 GPT 的 thin 布局重新设计 | 未开始（仅识别问题） | 无 | 参考工具 `se+1==us` 条件失败；userdata 有约 224 GiB 真实数据，metadata 独立且 80% 使用 |
| P16-0005 / P16-0006～0008 | 未开始/不启用 | 无 | 基线不匹配问题不解决前，继续增加补丁不能推进真机可用性 |
| 真机刷入 / 双系统原型 | **未授权、暂停** | 无 | 不刷 Task02/03 的 boot/init_boot/vendor_boot/DTBO/vbmeta/super/vendor_dlkm |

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

## 下一步（建议）

1. **暂停刷机**，不写入任何 Task02/03 镜像。
2. **首选离线路线**：寻找/等待 OnePlus 官方公开与当前 Android17 固件（`PJA110_17.0.2.301`）匹配的内核源码（实际内核 `g408877dae2c9`）；拿到后按默认 **Full LTO** 重编，保留完整配置/KMI/模块/DTB对照。
3. **布局离线设计**：以真实 GPT 为输入，设计不依赖 `super 后紧邻 userdata` 的新方案（如尾部缩容新增分区），明确数据备份/恢复与 `metadata` 保护；不得盲目重用 rawdump/splash_odm。
4. **若坚持降级 Android16**：先准备完整备份、确认可恢复固件与降级路径，再单独评估；当前未授权/未执行。
5. **替代目标**：若首要目标是日常双 Android 而非 dm-thin 移植，评估 DSU/GSI、工作资料/多用户等非侵入方案。
