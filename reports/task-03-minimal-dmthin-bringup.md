# Task 03：dm-thin 最小启用、P2 inline-crypto 与 P16-0002 离线编译验证

> 设备：OnePlus Ace 2 Pro（PJA110 / `xigua`）  
> 日期：2026-12-24（Asia/Shanghai）  
> 范围：在固定 Linux 5.15.180 基线的独立副本中，离线完成配置启用、P2-0001 回移适配、P16-0002 回移适配和主机侧 dm-thin/F2FS 功能验证。  
> **本阶段未连接、未读取、未操作任何真机；未修改 GPT/userdata；未刷入任何镜像；未修改官方远程仓库。**

## 1. 结论摘要

| 步骤 | 配置生成 | 对象编译 | 完整链接/打包 | 产物校验 | 运行验证 |
| --- | --- | --- | --- | --- | --- |
| Task03A：只开启 `CONFIG_DM_THIN_PROVISIONING=y` | 已完成 | 已完成 | 已完成，官方入口退出 0 | 有 | **未启动目标镜像** |
| Task03B：在 A 基础上加 P2-0001 inline-crypto 透传标志 | 配置未变 | 已完成（`dm-thin.o`） | 已完成，退出 0 | 有 | **未验证目标 inline crypto/FBE** |
| Task03C：在 B 基础上加 P16-0002 metadata checkpoint | 配置未变 | 已完成（`dm-thin.o`、`dm-transaction-manager.o`） | 已完成，退出 0 | 有 | **未做 metadata 耗尽/故障注入** |
| 主机侧 dm-thin + F2FS lab | 不适用 | 不适用 | 不适用 | 有日志 | **在 WSL 主机 6.18 内核上双卷读写、卸载、重挂、冷态检查通过；不是目标 5.15.180 的运行结果** |

总结：

1. **目标 5.15.180 源码可以启用 dm-thin 并完成构建。** `CONFIG_DM_THIN_PROVISIONING=y` 启用后，`DM_PERSISTENT_DATA`、`DM_BIO_PRISON`、`DM_BUFIO` 自动为 `=y`；最终 `System.map` 中存在 `dm_thin_insert_block` 等内建符号，官方构建入口退出 0。
2. **P2-0001 可以用很小的 5.15 适配进入构建。** 在 `common` 与 `msm-kernel` 两份 `dm-thin.c` 中，给 `thin-pool` 与 `thin` 两个 target 增加 `DM_TARGET_PASSES_CRYPTO`，目标版本从 1.22.0 改为 1.24.0；重新编译/链接/打包成功。
3. **P16-0002 经过一行上下文适配后也在 5.15.180 编译/链接成功。** 修补了 dm-thin 的 metadata 检查和 transaction-manager 的 shadow 分配错误路径；未做功能测试/故障注入。
4. **主机侧 dm-thin + F2FS 机制已经实际跑通**：两个 F2FS thin 卷独立写入，各自标记/校验值保留，卸载、`thin_check`、冷态重建后数据一致。同时观察到两卷各自报告约 280.9 MB 空闲，而底层池只剩约 228 MiB 数据块，说明 F2FS 逻辑余量并不会自动反映共享池真实余量。
5. 本阶段所有目标构建均使用 **`LTO=thin`**（为了迭代速度显式设置环境变量），不是 Task 02 的 Full LTO 默认值；源树因本地配置/补丁改动而有 `-dirty` 版本后缀。因此产物哈希、大小和耗时**不能直接与 Task 02 基线做同条件性能/体积比较**。
6. **尚无任何证据证明这些新镜像能在 Ace 2 Pro 真机启动，或能通过 Android FBE/wrapped-key 的硬件 inline crypto 路径。** 下一步若要继续，需要进入真机只读审计门槛；本文末尾列出需要用户连接真机的具体只读事项。

---

## 2. 基线与工作区

### 2.1 固定源码

沿用 Task 02 固定版本，没有更换：

| 对象 | 固定提交 / 分支 |
| --- | --- |
| `OnePlusOSS/android_kernel_common_oneplus_sm8550` | `f73647f94c84f5eabcaa00500594e152a29a4d38`，分支 `oneplus/sm8550_b_16.0.0_ace_2_pro` |
| `OnePlusOSS/android_kernel_oneplus_sm8550`（设备内核/配置） | `30483bd5380464b2fcdec9d5002ba4e4086620a0`，分支 `oneplus/sm8550_b_16.0.0_ace_2_pro` |
| `OnePlusOSS/android_kernel_modules_and_devicetree_oneplus_sm8550`（辅助构建树） | `de57127e10013d7269e791b43b8fce6718896e70`，同分支 |
| 官方构建清单 `OnePlusOSS/kernel_manifest`，`oneplus_ace2_pro_b.xml` | `9429a781afe67f89689269575937bb457ca158d2`（完整解析清单见 [task-02-resolved-manifest.xml](task-02-resolved-manifest.xml)） |

### 2.2 工作区隔离

- 保留 Task 02 基线工作区 `/home/builder/ace2pro-build` 不动；构建后复核其 `out/dist/Image` SHA-256 仍为 `1647eea2742a8fa026d53ae614be84741ccebb635c1948e5ed5e2ad67b242bd9`（Task 02 基线）。
- 通过 `rsync` 复制源码（排除 `out`、`kernel_platform/out`、`logs`、生成目录）到新的独立工作区 **`/home/builder/ace2pro-task03`**。复制后三棵树的 `HEAD` 与上表一致、已跟踪文件均干净；大小约 11 GB（未含构建输出）。
- 本阶段全部修改只发生在 **`/home/builder/ace2pro-task03` 非受版本控制的本地工作树**；没有 push 到任何 OnePlus 官方仓库，也没有修改 Task 02 基线的源码副本。
- 最终 Task03 副本相对于固定提交的改动只有（`common` 与 `msm-kernel` 各一份）：
  - `arch/arm64/configs/gki_defconfig`：1 行新增；
  - `drivers/md/dm-thin.c`：P2 的 flags/版本调整 + P16-0002 的 metadata helper/调用；
  - `drivers/md/persistent-data/dm-transaction-manager.c`：P16-0002 的 shadow 预分配/错误传播。
- 官方 `prepare_vendor.sh` 每次打包会在临时树删除跟踪的 `drivers/staging/greybus/tools/Android.mk`（common、msm-kernel 各一份）；每次构建后已用 `git checkout --` 从固定提交恢复，最终已跟踪状态只剩上述有意修改。
- 构建工作区与完整未压缩日志仍在 WSL；研究仓库保存了补丁、日志 gzip、校验和与摘要（见 [task-03-evidence/](task-03-evidence/)）。

### 2.3 构建调用方式与 LTO 说明

官方入口 `oplus_build_kernel.sh` 只把前两个参数转发给 `oplus_setup.sh`；我最初把 `thin` 作为第三个参数传入，它**没有生效**，第一次任务因此按源码默认配置继续 Full LTO。发现后在约 5.5 分钟主动中止，改为显式环境变量：

```bash
export LTO=thin
taskset -c 0-11 ./kernel_platform/oplus/build/oplus_build_kernel.sh kalama gki
```

日志实际显示 `LTO thin` 和 `Modifying LTO mode to 'thin'`，最终 `.config` 为 `CONFIG_LTO_CLANG_THIN=y`（不是 `CONFIG_LTO_CLANG_FULL=y`）。切换的原因纯粹是迭代速度/内存：Task 02 已测得 Full LTO 默认构建约 64 分钟、约 10.5 GiB RSS；Thin LTO 是官方脚本支持的档位，本次用它验证代码可编译可链接，**不等价于默认 Full LTO 发布产物**。

---

## 3. Task03A：只启用 dm-thin 配置

### 3.1 实际改动

在 `kernel_platform/common/arch/arm64/configs/gki_defconfig` 与 `kernel_platform/msm-kernel/arch/arm64/configs/gki_defconfig` 的 `CONFIG_DM_SNAPSHOT=y` 后各新增一行：

```diff
 CONFIG_DM_SNAPSHOT=y
+CONFIG_DM_THIN_PROVISIONING=y
 CONFIG_DM_INIT=y
```

补丁文件：[task-03-config-common.patch](task-03-evidence/task-03-config-common.patch)、[task-03-config-msm-kernel.patch](task-03-evidence/task-03-config-msm-kernel.patch)。两份配置原本内容不同（common 额外含 `CONFIG_OPLUS_SCHED_TUNE=y`、`CONFIG_ZSMALLOC=m`、`CONFIG_ZRAM=m`），但都缺 dm-thin；因此两份都必须加，避免 GKI Image 与设备模块配置不一致。

### 3.2 执行过程与结果

- **Full LTO 误选尝试**（12:46:24 开始）：由于 `thin` 第三参数没有传递给 `oplus_setup.sh`，LTO 仍为空/源码默认 Full LTO。发现后在约 5.5 分钟主动停止；日志保留 [task03a-full-lto-aborted.log.gz](task-03-evidence/task03a-full-lto-aborted.log.gz)。
- **Thin LTO 首次尝试**（12:52:16 开始）：`LTO=thin` 生效，GKI 构建完成并进入设备模块阶段；13:06:30 因会话/执行中断停在模块阶段，**不是编译错误**。日志保留 [task03a-thin-interrupted.log.gz](task-03-evidence/task03a-thin-interrupted.log.gz)。
- **恢复完成**（13:25:01–13:36:19）：从未完成的输出续跑同一配置，退出码 **0**。`/usr/bin/time` 对续跑阶段记录 **11:18.50**，最大 RSS **461,284 KiB**。这是复用前次部分对象后的续跑时间，不是从零构建耗时/性能基准。
- 该续跑日志：[task03a-dmthin-config.log.gz](task-03-evidence/task03a-dmthin-config.log.gz)；摘要：[task-03a-summary.txt](task-03-evidence/task-03a-summary.txt)；产物校验：[task-03a-SHA256SUMS.txt](task-03-evidence/task-03a-SHA256SUMS.txt)。

### 3.3 生成配置与产物证据

最终 `out/dist/.config`（也是构建期设备内核 `.config`）确认：

```text
CONFIG_LTO_CLANG=y
CONFIG_LTO_CLANG_THIN=y
CONFIG_CFI_CLANG=y
CONFIG_BLK_DEV_DM=y
CONFIG_DM_BUFIO=y
CONFIG_DM_BIO_PRISON=y
CONFIG_DM_PERSISTENT_DATA=y
CONFIG_DM_THIN_PROVISIONING=y
CONFIG_F2FS_FS=y
```

- 配置 SHA-256：`206c208fb25d595b931491637ebc4bc8a0d4f6fdd5022fced61b68dcbd0c7ed6`。
- `System.map` 确认内建 dm-thin 已进入链接结果，例如 `dm_thin_insert_block`、`dm_thin_find_block`、`dm_thin_remove_range` 等符号；这不是只改了未使用的 `.config`。
- 版本串：`Linux version 5.15.180-android13-8-o-gf73647f94c84-dirty ...`（`-dirty` 来自本地配置/补丁，符合预期）。
- 产物仍为 439 个 `.ko`、5 个 `.dtb`、16 个 `.dtbo`、12 个 `.img`；`Image` 42,269,184 bytes，SHA-256 `5f701b168112789b690180bf2d6ff4a6c322da0caa6a7767b55ebe1428982bad`；`vmlinux` 517,051,112 bytes，SHA-256 `7c3fde02cad7d841275eff90ed31855ab134aa8ca39cab4b8021c61edb7cf0c9`。

**结论：** 在固定 5.15.180 源码上，dm-thin 的内核配置启用、编译、链接与官方打包均可完成。此项验证了“能构建并链接内建 dm-thin”；**没有运行目标镜像，也没有验证 dm-thin 在真机 UFS 上的实际行为**。

---

## 4. Task03B：P2-0001 dm-thin inline-crypto 标志

### 4.1 实际改动

在 `common` 与 `msm-kernel` 两份 `drivers/md/dm-thin.c` 做相同改动，补丁：[task-03-p2-inline-crypto.patch](task-03-evidence/task-03-p2-inline-crypto.patch)：

```diff
 static struct target_type pool_target = {
 	.name = "thin-pool",
 	.features = DM_TARGET_SINGLETON | DM_TARGET_ALWAYS_WRITEABLE |
-		    DM_TARGET_IMMUTABLE,
-	.version = {1, 22, 0},
+		    DM_TARGET_IMMUTABLE | DM_TARGET_PASSES_CRYPTO,
+	.version = {1, 24, 0},
...
 static struct target_type thin_target = {
 	.name = "thin",
-	.version = {1, 22, 0},
+	.features = DM_TARGET_PASSES_CRYPTO,
+	.version = {1, 24, 0},
```

这是参考 P2-0001（原上下文从 `.version = {1, 23, 0}` 改为 `{1, 24, 0}`）对目标 5.15.180 的最小适配：目标原版本为 1.22.0，适配后统一升到 1.24.0；核心语义未变。`DM_TARGET_PASSES_CRYPTO` 宏在目标 `include/linux/device-mapper.h:282` 已存在，`dm-table.c` 的能力协商逻辑也在 Task 01 中核对过。

### 4.2 执行结果

- 纯增量调用：13:37:38–13:53:27，官方入口退出码 **0**；`/usr/bin/time` 记录 **15:48.52**，最大 RSS **6,809,960 KiB**（约 6.49 GiB）。
- 构建日志确认 `CC drivers/md/dm-thin.o` 并完成 `LTO vmlinux.o`、BTF、Image 与设备打包；日志：[task03b-p2-inline-crypto.log.gz](task-03-evidence/task03b-p2-inline-crypto.log.gz)；摘要：[task-03b-summary.txt](task-03-evidence/task-03b-summary.txt)。
- 配置 SHA-256 未变（`206c208f…`），仍 `CONFIG_DM_THIN_PROVISIONING=y`、`CONFIG_LTO_CLANG_THIN=y`。
- `Image` 42,269,184 bytes，SHA-256 `95b9aaa84b72b3301331c8c414523864017dbc25550fec6a298aafcdc1723640`；`vmlinux` SHA-256 `df7775b1aef7b9314e4f28eabc78db9707070e126918450cc8dbc006eb2c30f0`。`Module.symvers` 哈希与 A 步骤相同（`f5f03985…`），符合“仅 target 能力位/版本变化、未新增导出符号”的静态预期。
- 完整哈希：[task-03b-SHA256SUMS.txt](task-03-evidence/task-03b-SHA256SUMS.txt)。

**已验证：** 改动可编译、可链接、可打包。  
**未验证：** 目标内核实际启用了 `DM_TARGET_PASSES_CRYPTO` 后，OnePlus UFS/ICE 的 keyslot、wrapped-key、FBE 是否真正走硬件 inline crypto；本次未启动该 Image，更没有真机 crypt 测试。WSL 主机内核也没有 `CONFIG_FS_ENCRYPTION_INLINE_CRYPT`，主机 lab 不能补足这一点。

---

## 5. Task03C：P16-0002 metadata checkpoint / transaction-manager

### 5.1 适配与改动

以参考 P16-0002 为基础，只改一处目标 5.15 的上下文词（`unsigned int bucket` → 目标源码的 `unsigned bucket`），使全部 14 个 hunk 通过 `git apply --check`（dm-thin.c 4 个，transaction-manager.c 8 个；行号按目标自动偏移）。补丁：[task-03-p16-0002-metadata-checkpoint.patch](task-03-evidence/task-03-p16-0002-metadata-checkpoint.patch)。

实际语义与 Task 01 审计一致：

- `dm-thin.c`：新增 `ensure_metadata_space_for_mapping()`；在 `process_prepared_mapping()` 的 `dm_thin_insert_block()` 前、`process_prepared_discard_no_passdown()` 的 `dm_thin_remove_range()` 前检查 metadata 空闲，并在归零时先尝试 `commit(pool)`。
- `persistent-data/dm-transaction-manager.c`：`shadow_info` 预先分配，`dm_tm_new_block()`、`dm_tm_shadow_block()` 的失败可返回 `-ENOMEM`；`dm_tm_pre_commit()` 检查粘性 `shadow_error`。
- 同样分别应用到 `common` 和 `msm-kernel` 两份树（目标文件存在且基线相同）。

### 5.2 执行结果

- 13:56:15–14:11:10，退出码 **0**；`/usr/bin/time` **14:55.45**，最大 RSS **6,809,904 KiB**。
- 日志确认 `CC drivers/md/dm-thin.o`、`CC drivers/md/persistent-data/dm-transaction-manager.o`，并完成完整链接和打包；[task03c-p16-0002-build.log.gz](task-03-evidence/task03c-p16-0002-build.log.gz)。
- 配置未变（仍 `206c208f…`、dm-thin=y、LTO thin）。`Image` SHA-256 `ac264a62cca6e47a70e05aec067198662e9a9779ce77cb6bed364f0233c74a07`；`vmlinux` 517,052,592 bytes、SHA-256 `be36874113b883e9793a4a59c81d02640add328c4165ef7b9d4983be844bc4f6`。
- 产物摘要：[task-03c-summary.txt](task-03-evidence/task-03c-summary.txt)，校验：[task-03c-SHA256SUMS.txt](task-03-evidence/task-03c-SHA256SUMS.txt)，最终源补丁：[task-03-final-source-common.patch](task-03-evidence/task-03-final-source-common.patch) / [task-03-final-source-msm-kernel.patch](task-03-evidence/task-03-final-source-msm-kernel.patch)。

**已验证：** P16-0002 可在目标 5.15.180 树中编译、链接并通过官方打包。  
**未验证：** metadata 耗尽、shutdown、space-map 错误等运行时/故障路径；未做故障注入或压力测试。不能据此宣称“metadata 耗尽安全已经验证”。

---

## 6. 主机侧 dm-thin + F2FS 双卷 lab（不是目标内核运行）

### 6.1 环境

- 在同一 WSL2 Ubuntu 环境的 **主机内核 `6.18.33.2-microsoft-standard-WSL2`** 上，以 root 加载内核自带模块：`dm_thin_pool`、`f2fs`、`dm_persistent_data`、`dm_bio_prison`。主机配置中它们为 `=m`；这和目标 5.15.180 GKI 内建 `=y` 不是同一个二进制。
- 使用独立普通文件 + 专用 loop 设备：`64 MiB` metadata、`512 MiB` data；`dmsetup` 创建 `thin-pool`（1 MiB chunk，`error_if_no_space`）和两个 logical thin 卷 A/B，各自 `mkfs.f2fs`，挂载在 `/home/builder/dmthin-lab/mnt-a|b`。
- 没有使用真实块盘或手机分区；lab 后已清理 dm 映射/loop，`dmsetup ls` 为空、`losetup -a` 为空。

### 6.2 实际结果

脚本：[scripts/task-03-host-dmthin-lab.sh](../scripts/task-03-host-dmthin-lab.sh)；完整输出：[task-03-host-dmthin-lab.log](task-03-evidence/task-03-host-dmthin-lab.log)。

- 创建 pool 成功，初始状态（数据块 512 个，metadata 块 16384 个）：

```text
0 1048576 thin-pool 0 1650/16384 0/512 - rw discard_passdown error_if_no_space - 1024
```

- A、B 两个 F2FS 卷分别写入独立的 `marker.txt` 和 **128 MiB** 随机数据；两卷都读写成功，校验值互不相同且可核对。
- 写入后 pool 状态数据块 **284/512 used**；两个 F2FS 卷各自 `df` 都显示总量 534,773,760 B、可用 280,866,816 B。也就是说，两卷报告的逻辑可用量合计约 561.7 MB，而底层池按 chunk 信息仅余约 228 MiB（512−284 个 1 MiB chunks）。这是实际观察到的“逻辑空闲量不能代表共享物理余量”，支持后续 P16-0005 容量反馈的必要性，也说明它仍只是报告。
- B 单独卸载挂载后标记/哈希一致；A 卸载挂载后标记可读。
- 两卷均卸载、移除 thin 映射与 pool 后执行 `thin_check <meta_loop>` 通过（`TRANSACTION_ID=0`，`METADATA_FREE_BLOCKS=16383`，mapping/space-map 检查通过）。
- 用同一 metadata/data 重新创建 pool 与 A/B，重新挂载后两个 marker 和 128 MiB 文件的 SHA-256 与冷态前**完全一致**，pool 状态仍为 284/512。lab 脚本以 `=== all host-lab checks passed ===` 结束，退出码 0。

### 6.3 这份主机验证覆盖/不覆盖什么

**已实际覆盖：** Linux dm-thin 元数据/数据设备创建，两个独立逻辑卷的 F2FS 格式化/挂载/读写，互不相同的文件数据，共享物理池计数变化，热卸载挂载，冷态 `thin_check` 和重建后的数据保留。

**未覆盖/不能外推：**

- 不是目标 5.15.180 内核或 OnePlus 设备；目标 Image 没有在 QEMU 或真机上启动。
- WSL 主机内核配置缺少 Android FBE 所需的内联加密支持（未启用 `FS_ENCRYPTION_INLINE_CRYPT` / `BLK_INLINE_ENCRYPTION`），因此**没有验证 P2 对应的硬件 inline crypto、wrapped key、KeyMint/FBE**。主机上 `dm-crypt` 模块虽存在，本次也未用其替代验证。
- 没有验证 OnePlus 的 UFS/ICE 驱动、厂商 dm-thin 行为、AVB、启动、Virtual A/B、`/data` 挂载和凭据隔离。
- 未在池满、并发写、掉电、异常 I/O 下测试；这仍是后续工作。

---

## 7. 错误、中断与处理

| 事件 | 影响/处理 |
| --- | --- |
| Windows 原生不适合构建 | 沿用 Task 02 的 WSL2 Ubuntu 22.04；本阶段没有在 Windows 原生重试。 |
| `oplus_build_kernel.sh` 只转发 `$1,$2`，不转发第三个 `thin` 参数 | 首次 Task03A 实际仍走 Full LTO；发现后主动中止，改为 `export LTO=thin`，后续 A/B/C 均为 Thin LTO。未修改官方脚本。 |
| Task03A Thin LTO 首次运行被中断 | 13:06:30 停在设备模块编译阶段，不是源码/链接错误；用同一工作区续跑后退出 0。日志同时保留中断前/续跑后两个文件。 |
| 官方入口 `vendor/oplus/kernel/prebuilt/vendorsetup.sh` 缺失、`mktemp` 父目录不存在、PGO 空变量告警 | 与 Task 02 相同；脚本继续并退出 0。清单缺失的 vendor 预编译设置来源仍未确认。 |
| DTC 产生一些 `Failed prerequisite`/overlay 警告、部分 `ld.lld` 栈帧超限告警 | 不阻止本阶段退出 0；未修改源码处理；不能据此宣称与官方发布完全等价。 |
| `prepare_vendor.sh` 删除跟踪的 `Android.mk` | 每次构建后已从固定提交恢复；最终两个源码树只保留本阶段有意改动（配置 + P2 + P16-0002）。 |
| 任务续跑（工具会话）中断 | 使用可追踪的后台任务重新续跑并收集退出码；最终 A/B/C 均有明确 `TASK03x_EXIT_CODE=0` 与产物快照。 |

---

## 8. 尚未解决问题与边界

1. **目标 Image 从未启动。** 没有在 QEMU/真机验证内核启动、initramfs、AVB/签名、DTBO/DTB、vendor_boot 或模块加载；编译成功只是必要条件。
2. **P2 的运行时 inline crypto 完全未验证。** 目标 OnePlus UFS/ICE keyslot、FBE wrapped-key、`inlinecrypt_optimized` 模式是否因 flags 生效仍需目标内核在受控设备上观察；WSL 主机 lab 不支持该路径。
3. **P16-0002 的运行/故障行为未验证。** 没有做 metadata 低空间、transaction-manager 分配失败、checkpoint 重试、掉电/重挂闭环；本阶段只证明可编译/链接/打包。
4. **仅用 Thin LTO。** 没有用默认 Full LTO 重编 Task03 C 组合；Thin/Full 的 vmlinux、Image、模块地址/大小会不同。若后续要以实际发布级构建作为种子，应安排一次 Full LTO 构建并记录其资源时间。
5. **没有从零可重复性测试。** A、B、C 是同一工作区的配置增量/增量构建，未做第二次干净独立重建；B/C 的 `-dirty` 版本串是预期。主机 lab 只验证机制，不验证目标编译产物。
6. **vendor 预编译设置缺失（Task 02 遗留）** 仍未解决；完整 stock 模块列表、`init_boot` 大小异常/是否正确、`vendor_boot`、目标 DTBO 选择方式也未对照。
7. **后续容量反馈/预留尚未实施。** P16-0003/0004/0005 没有加入当前 Task03 副本；P16-0006～0008 实验件未移植，符合第一阶段边界。
8. **未做真正 OnePlus 只读审计。** 解锁资格、真实 GPT、stock 镜像与模块、恢复能力均未读取/确认——这些需要用户连接真机并明确指定范围。

---

## 9. 下一步建议与需要真机的事项

### 9.1 离线工作可继续做（不需要真机）

- 用 **Full LTO** 重建 Task03C 组合，得到与默认配置一致的里程碑产物；记录大小/时间并保留哈希。
- 为 P2/FBE 编写可执行的 host/QEMU 验证计划；若要验证 inline crypto，需要准备支持 FS_ENCRYPTION/inline crypto 的测试内核与环境，而非当前 WSL 6.18 主机。
- 单独设计 P16-0005 的 5.15 F2FS 容量反馈适配（注意其报告语义和写满保护边界）；本次未做。
- 清理/核对 vendor 预编译缺失问题，构建与 stock 的差异清单。

### 9.2 **下一步若继续，需要用户连接真机（只读）**

在未经用户明确告知并同意前不会连接手机。需要真机参与的下一步只应是**只读审计**，至少包括：

1. 确认具体机型/地区版本/当前固件、当前槽位、Bootloader 是否已官方解锁、是否可申请深度测试；若仍锁定则停止。
2. 读取当前 GPT 分区布局与大小（只读摘要，不写入），确认 `super`、`userdata`、`metadata` 等关系；仅在用户明确同意后读取。
3. 读取/记录 stock 启动镜像与模块清单的版本/哈希（只读/从固件包提取，不覆盖设备），对照本次构建。
4. 确认恢复/救砖路径和备份状态。

**在此之前不要刷入本阶段任何镜像，也不要把编译/主机 lab 成功写成“目标机可运行”。**

---

## 附录：本阶段证据

- [Task03A 配置补丁（common）](task-03-evidence/task-03-config-common.patch) / [msm-kernel](task-03-evidence/task-03-config-msm-kernel.patch)
- [P2-0001 适配补丁](task-03-evidence/task-03-p2-inline-crypto.patch)（common 与 msm-kernel 两份 diff 哈希相同）
- [P16-0002 适配补丁](task-03-evidence/task-03-p16-0002-metadata-checkpoint.patch)
- [最终 common 源补丁](task-03-evidence/task-03-final-source-common.patch) / [最终 msm-kernel 源补丁](task-03-evidence/task-03-final-source-msm-kernel.patch)
- 产物校验：[Task03A](task-03-evidence/task-03a-SHA256SUMS.txt) / [Task03B](task-03-evidence/task-03b-SHA256SUMS.txt) / [Task03C](task-03-evidence/task-03c-SHA256SUMS.txt)
- 摘要与日志：[Task03A 摘要](task-03-evidence/task-03a-summary.txt)、[Task03A 续跑日志](task-03-evidence/task03a-dmthin-config.log.gz)、[Task03A Full LTO 中止日志](task-03-evidence/task03a-full-lto-aborted.log.gz)、[Task03A Thin 中断日志](task-03-evidence/task03a-thin-interrupted.log.gz)、[Task03B 日志](task-03-evidence/task03b-p2-inline-crypto.log.gz)、[Task03C 日志](task-03-evidence/task03c-p16-0002-build.log.gz)
- 主机 lab：[脚本](../scripts/task-03-host-dmthin-lab.sh) / [日志](task-03-evidence/task-03-host-dmthin-lab.log)
- 产物快照位置（WSL 本地，不随仓库分发）：`/home/builder/ace2pro-task03-artifacts/03a|03b|03c`；目标构建输出：`/home/builder/ace2pro-task03/out/dist` 和 `device/qcom/kalama-kernel/`。
