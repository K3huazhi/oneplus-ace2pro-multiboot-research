# Task 07：官方 ColorOS 16 回滚后的只读复核

> 时间：2026-12-25 13:15（Asia/Shanghai）  
> 设备：OnePlus Ace 2 Pro（PJA110 / OP5943L1 / xigua-22851）  
> 方式：用户完成官方回滚后连接设备；本次仅通过 ADB shell 只读读取。**没有刷写、root、清数据或修改设备。**  
> 前置：[Task 06 回滚选项](task-06-rollback-option.md)、[Task 04 真机只读审计](task-04-device-readonly-audit.md)。

## 1. 结论摘要

1. **设备已经是官方 Android 16 / ColorOS 16 基线**：`PJA110_16.0.3.500(CN01)`、SDK 36、OTA `PJA110_11.H.11_3110_202601292238`、构建 `T.d23ed3_153c750_152d292`（2026-01-29，安全补丁 2026-02-01）。此前移植版 `PJA110_17.0.2.301(CN01)` 和 `g408877dae2c9` 已不再运行。
2. **解锁状态仍为 orange，root 不在当前 ADB 会话中**：`ro.boot.verifiedbootstate=orange`、`ro.boot.flash.locked=0`；`adb shell id` 为 `uid=2000(shell)`，`which su` 无结果，无法读取 `/data/adb`。这是刚回滚后的干净系统；不要在未授权情况下重新 root。
3. **公开 f736 源码与官方 16.0.3.500 的关系比之前更明确，但不能用原始内核版本串做唯一判定**：
   - 实际官方内核：`5.15.180-android13-8-o-01176-g6333b0dbc8ed`，构建于 2025-12-12。
   - 公开 common `f73647f94c84` 与 modules `de57127e1001` 的提交消息都是 **`Synchronize code for OnePlus PJA110_16.0.3.500(CN01)`**。
   - 公开 OSS 同步提交（2026-03-11 发布）的 commit hash 与厂商内部构建 hash `g6333b0dbc8ed` 不同是预期现象；**Task 06 中写死的“回滚后版本串必须包含 gf736”过于严格，应改为结合版本/提交消息、实际配置和后续重建验证判断**。
   - 官方 ColorOS16 的 `/proc/config.gz`（6,996 行）与 Task02 生成的 GKI 配置同为 6,996 行，实质差异只有 2 项：`ARCH_SUPPORTS_PGO_CLANG`（官方 `y`，Task02 `n`）和 `UNUSED_KSYMS_WHITELIST` 构建根路径。此前移植 Android17 配置还多一个 `OPLUS_FEATURE_SCHED_DDL=y` 差异；降级后这个差异消失，进一步支持“公开 f736 是官方 16.0.3.500 对应的 OSS 快照”。
4. **数据已被官方回滚清空到接近初始化状态**：`/data` 总量 479,124,540 KiB，已用 7,901,324 KiB（2%），可用 471,092,144 KiB（约 449.3 GiB）。因此之前 Task04/Task05 的“约 224 GiB 真实数据不能丢”不再是当前机器状态；但这不改变我们对分区的谨慎：**Task04 的 GPT 是回滚前读取的，降级后因无 root 尚未重新 dump/校验 GPT**，只确认 `super -> sda6`、`userdata -> sda14`、`metadata -> sda11` 名称未变、`/data` 容量总量相同。
5. **结论：回滚方向正确，源码阻塞大幅缓解，但还不能直接刷 Task03。** 下一步转入离线 **Full LTO 重建与对比**（用匹配的 f736 源码、官方实际 GKI 配置线索和 Task03C 补丁），验证 KMI/模块/启动链后再讨论设备写入；当前手机已无个人数据压力，是更合适的实验机起点。

## 2. 实际看到的状态

### 2.1 系统与启动状态

| 属性 | 降级后实测 |
| --- | --- |
| 品牌/型号/设备 | OnePlus / PJA110 / OP5943L1 |
| Android / SDK | **16 / 36** |
| 显示版本 | **`PJA110_16.0.3.500(CN01)`** |
| OTA 标识 | `PJA110_11.H.11_3110_202601292238` |
| 增量/指纹 | `T.d23ed3_153c750_152d292`；`OnePlus/PJA110/OP5943L1:16/BP2A.250605.015/T.d23ed3_153c750_152d292:user/release-keys` |
| 构建日期/安全补丁 | 2026-01-29 20:47:20 CST / 2026-02-01 |
| 当前槽位 | `_a` |
| 硬件/项目号 | `qcom`，`androidboot.prjname=22851` |
| Bootloader / 锁定属性 | **`ro.boot.verifiedbootstate=orange`、`ro.boot.flash.locked=0`**；属性一致，不再有移植 Android17 时的 green/locked 伪装冲突 |
| SELinux | Enforcing |
| 加密 | `ro.crypto.state=encrypted`、`ro.crypto.type=file`、`ro.crypto.metadata.enabled=true` |

### 2.2 实际内核与配置

```text
Linux version 5.15.180-android13-8-o-01176-g6333b0dbc8ed
#1 SMP PREEMPT Fri Dec 12 11:37:03 UTC 2025 aarch64
Android (8508608, based on r450784e) clang 14.0.7 / LLD 14.0.7
```

- `/proc/config.gz` 可由 shell 读取（41,392 bytes gzip，6,996 行，gzip SHA-256 `ed10b3f4…` 见 [gki-config-sha256.txt](task-07-evidence/gki-config-sha256.txt)）；已保存为 [device-gki-config.gz](task-07-evidence/device-gki-config.gz)。
- 关键值：

```text
# CONFIG_DM_THIN_PROVISIONING is not set
CONFIG_DM_DEFAULT_KEY=y
CONFIG_DM_CRYPT=y
CONFIG_BLK_DEV_DM=y
CONFIG_F2FS_FS=y
CONFIG_FS_ENCRYPTION=y
CONFIG_FS_ENCRYPTION_INLINE_CRYPT=y
CONFIG_BLK_INLINE_ENCRYPTION=y
CONFIG_LTO_CLANG=y
CONFIG_LTO_CLANG_FULL=y
# CONFIG_LTO_CLANG_THIN is not set
CONFIG_CFI_CLANG=y
CONFIG_MODVERSIONS=y
```

- 官方 ColorOS16 GKI 配置 vs Task02 GKI 配置：两条配置均为 6,996 行；仅有 2 项实质差异（PGO 支持项、`UNUSED_KSYMS_WHITELIST` 路径）。完整列表：[config-delta-vs-task02-gki.txt](task-07-evidence/config-delta-vs-task02-gki.txt)。
- 官方 vs Task03 的 GKI 配置差异为 7 项：除上述 2 项外，还有 Task03 新增的 `DM_THIN_PROVISIONING`/`DM_PERSISTENT_DATA`/`DM_BIO_PRISON` 与 Full→Thin LTO 改动（其中 `DM_BIO_PRISON`/persistent data 为 dm-thin 选中项）。这说明官方运行配置仍是“未启用 dm-thin、Full LTO”，与 Task03 实验配置的差别符合预期。

### 2.3 公开源码与版本串对应（重要修正）

- 2026-12-25 再次用 GitHub API 查到最新分支消息：
  - common `f73647f94c84f5eabcaa00500594e152a29a4d38` @ 2026-03-11：`Synchronize code for OnePlus PJA110_16.0.3.500(CN01)`。
  - modules/devicetree `de57127e10013d7269e791b43b8fce6718896e70` @ 2026-03-11：同一消息。
  - device `30483bd5380464b2fcdec9d5002ba4e4086620a0`：最新消息对应 `PJA110_16.0.2.400(CN01)`（设备树仓库在上层 modules 仓库统一同步，需按实际文件对照）。
- 官方运行内核的内部 hash `g6333b0dbc8ed` 与公开提交 hash `f73647f94c84` **不一致是 OSS 发布同步提交与厂商内部构建提交的命名差异，不能单独据此判为源码不匹配**；但也不能只凭显示版本就宣称源码绝对相同。验证方法是：用公开源码和官方匹配的编译/配置做 Full LTO 重建，并比较 KMI/模块/设备产物。
- 详情：[source-sync-notes.txt](task-07-evidence/source-sync-notes.txt)。

### 2.4 root、存储与受限读取

- `adb shell id`：`uid=2000(shell)`，context `u:r:shell:s0`；`ro.debuggable=0`、`ro.adb.secure=1`。`which su` 无结果；`ls /data/adb` 权限拒绝，因此当前会话没有 root。**本次没有运行 `adb root`、su、Magisk/KernelSU，也没有为此修改设备。**
- `/data`：`/dev/block/dm-69`，F2FS inlinecrypt；总量 479,124,540 KiB、已用 7,901,324 KiB（2%）、可用 471,092,144 KiB。回滚后它接近新初始化状态；官方的回滚会清空数据，用户需自行确认其原有 224 GiB 数据是否已另行备份（本次只读未检查备份）。
- 作为 shell 无法读取：`/proc/bootconfig`、`/proc/partitions`、raw block 设备、`/sys/class/block/sda/size`、`/metadata` 统计。`/dev/block/by-name` 可见的链接仍是：`super -> sda6`、`userdata -> sda14`、`metadata -> sda11`。
- 因此 Task04 的原始 GPT 表/启动链哈希/`metadata` 使用率是回滚前状态，**不能直接视为回滚后的证明**；后续拿到 root/恢复环境后应重新做 Task04 的只读 GPT/分区/启动链审计。`/data` 总量/挂载路径与名称未变是支持分区布局大概率未变的线索，不是完整验证。

## 3. 对项目的影响

### 好消息

- 从移植 Android17 回到官方 16.0.3.500，公开 f736 源码/配置的对应关系得到强证据：common/modules 提交消息直接点名该版本，实际内核配置与 Task02 GKI 配置几乎一致。
- 现在的 `ColorOS16` 是官方系统，不再是移植版混合内核；Bootloader 解锁状态一致、无 root 干扰，是更干净的复现实验基础。
- 用户回滚导致现有数据几乎清空，直接消除了 Task05 中“保留 224 GiB 数据”的阻碍；方向 A（破坏性重建）从“不可接受的数据丢失”变成“可在全新实验状态上评估的设计候选”。但仍需一份可用于再次回滚的官方完整包/恢复流程。

### 尚未解决

- **公开源码对应不等于已证明与设备二进制完全相同**；需要用官方匹配配置做 Full LTO 重建并检查 KMI/模块/DTB/启动链差异。
- 现在没有 root/TWRP 恢复环境：无法重读 GPT、`/metadata`、启动分区哈希，也无法运行需要 root 的多系统切换/布局工具。是否、何时重新 root 需要用户另行确认。
- Task03 产物是 Thin LTO、配置里 `ARCH_SUPPORTS_PGO_CLANG=n` 等与官方构建存在差异；**Task03 的 Image/init_boot 仍不是最终可刷镜像**。
- dm-thin 布局/GPT 重排、P2 的 FBE/inline crypto 真机验证、P16-0002 故障路径、P16-0005 等均未做。
- 回滚会重新初始化/清空数据；后续每次实验都应先确认恢复包和备份。不要把“回滚成功”当作刷写 Task03 的授权。

## 4. 下一步建议

1. **离线 Full LTO 重建**：基于同一套固定源码（common f736 / device 30483 / modules de571）和 Task03C 的配置+P2+P16 补丁，用源码默认 **Full LTO** 重新构建；对照官方实际 GKI 配置检查 `ARCH_SUPPORTS_PGO_CLANG` 等差异如何处理（不直接改官方源码），保存产物哈希与日志。
2. **与官方基线对照**：用新构建的 `System.map`/`Module.symvers`/自建模块与公开基线/Task02 记录比较；如需真机实际模块/KMI，先决定是否重新使用 root/恢复环境（当前 root 不在，不能偷偷提权）。
3. **重新做只读 GPT/启动链审计**：在恢复 root 或进入 TWRP/fastboot 只读环境后确认 GPT/metadata/启动分区；如果与 Task04 相同，Task05 的方向 A 算术可作为破坏性实验设计的起点（当前 userdata 几乎为空，风险焦点转为恢复包与安装器）。
4. **真机写入前仍需**：可供恢复的官方完整固件流程已由用户实践过但应留档、完整备份、布局提案独立复核、FBE/inline crypto 与 KMS/KSU/root 需求评估，以及用户明确刷机授权。

## 5. 证据索引

- [downgraded-device-identity.txt](task-07-evidence/downgraded-device-identity.txt)
- [device-gki-config.gz](task-07-evidence/device-gki-config.gz) / [config-delta-vs-task02-gki.txt](task-07-evidence/config-delta-vs-task02-gki.txt) / [gki-config-sha256.txt](task-07-evidence/gki-config-sha256.txt)
- [source-sync-notes.txt](task-07-evidence/source-sync-notes.txt)
- Task06 回滚方案：[task-06-rollback-option.md](task-06-rollback-option.md)；Task03 构建证据：[task-03-evidence/](task-03-evidence/)。证据校验见 [task-07-evidence/SHA256SUMS](task-07-evidence/SHA256SUMS)。
