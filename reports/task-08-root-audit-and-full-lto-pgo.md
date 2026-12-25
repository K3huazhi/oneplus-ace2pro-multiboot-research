# Task 08：root 级回滚后只读复核与 Full LTO + PGO 重建

> 时间：2026-12-25 13:15–13:25（root 只读复核）；2026-12-25 13:27:28–2026-12-26 00:43:27（离线 Full LTO+PGO 构建）  
> 设备：官方 ColorOS16 · PJA110_16.0.3.500(CN01)  
> 边界：**没有对手机执行刷写、清数据、root 安装或分区修改。** 本次仅用用户已开放的 root ADB 读取；所有构建在 WSL 离线完成。

## 1. 结论摘要

1. 回滚后设备为官方 Android16 `PJA110_16.0.3.500(CN01)`；当前 root 可用：ADB shell `uid=0(root)`、SELinux Enforcing、上下文 `u:r:ksu:s0`。
2. **root 级重读的 sda GPT 与 Task04 完全同几何**：14 个分区、LBA/大小完全一致，主/备 GPT 头与 entries CRC 均通过、两表 entries 一致。回滚没有改变分区表布局。
3. `/data` 与 `/metadata` 是回滚后重新初始化的数据：`/data` 约 2% 使用（7.97 million KiB / 479.12 million KiB）；`/metadata` 为 57% 使用（63,488 KiB，已用 35,852 KiB），不再是回滚前的 80%。FBE/inlinecrypt 配置与回滚前一致。
4. 官方 active slot `_a` 启动分区内容已更换：`boot_a`、`init_boot_a`、`vendor_boot_a`、`dtbo_a`、`vbmeta*` 的 SHA-256 均不同于 Task04 移植 Android17 时的读数；后续任何比较必须以新哈希为基线。
5. **Full LTO + 官方 PGO profile 的 Task03C 组合重建成功，退出码 0。** 生成 `Image`（54,323,712 B）、`vmlinux`、439 个 `.ko`、5 `.dtb`、16 `.dtbo`、12 `.img`；`DM_THIN_PROVISIONING=y`、`LTO_CLANG_FULL=y`、`ARCH_SUPPORTS_PGO_CLANG=y`，PGO 日志确认实际使用 `vmlinux_v1.profdata`（`kpgo use profile`）。
6. **仍不能直接刷机。** Task08 产物尚无 KMI/ABI 等价证明、未验证启动/签名/加密/真机运行；`init_boot.img` 仍只有 2,048 bytes，而真机官方 init_boot 是独立的大 ramdisk；Task03 布局工具仍未适配真实 GPT。下一步应先做 KMI/模块/启动产物差异对照和布局/安装器设计，再请求单独的刷机授权。

## 2. root 级只读复核（官方 ColorOS16）

### 2.1 root/启动状态

```text
adb shell id: uid=0(root) gid=0(root) groups=... context=u:r:ksu:s0
getenforce: Enforcing
/data/adb and /data/adb/ksu present
```

- `/proc/bootconfig`：`androidboot.verifiedbootstate="orange"`、`androidboot.slot_suffix="_a"`、`androidboot.prjname="22851"`、`androidboot.hardware="qcom"`。
- `getprop`：`ro.boot.verifiedbootstate=orange`、`ro.boot.flash.locked=0`，与 bootconfig 一致（不再是移植版 green/locked 冲突）。
- 设备/系统事实（Task07 已记录，root 复核一致）：`PJA110_16.0.3.500(CN01)`、Android16/SDK36、内核 `5.15.180-android13-8-o-01176-g6333b0dbc8ed`。`/proc/config.gz` 与 Task02 GKI 配置只差 PGO 支持/构建路径两项。详见 [Task07](task-07-post-rollback-audit.md) 与 [Task07 证据](task-07-evidence/)。

### 2.2 GPT：回滚后与 Task04 逐项相同

用 root 读取 `/dev/block/sda` primary 16 KiB window 和 backup 32 KiB window，在 Windows 本地解析，不向设备写文件。结果：

- GPT logical block = 4096 bytes；`current_lba=1`、`backup_lba=123812863`、`first_usable=6`、`last_usable=123812858`；32 entries。
- Primary header CRC 通过，primary entries CRC 通过；backup header CRC/backup entries CRC 通过；primary entries == backup entries。
- 14 个分区名字、起始 LBA、结束 LBA、大小与 Task04 **完全一致**（程序比较 `rows == oldrows` 为 True）。`sda-gpt-summary.txt` 已在 [task-08-evidence](task-08-evidence/sda-gpt-summary.txt) 重生成并注明回滚后重采。

关键布局不变：

```text
super        sda6   LBA 8,712 .. 3,940,871      16,106,127,360 B (15 GiB)
vbmeta_system_a/b, vbmeta_vendor_a/b ...         7 个小分区
metadata     sda11  LBA 3,940,936 .. 3,957,319   64 MiB
rawdump      sda12  LBA 3,957,320 .. 4,022,855   256 MiB
splash_odm   sda13  LBA 4,022,856 .. 4,031,211   34,226,176 B
userdata     sda14  LBA 4,031,212 ..123,812,858  490,625,626,112 B (~456.93 GiB)
```

- GPT 仍是连续铺满、无空洞；`super` 与 `userdata` 仍不相邻（90,340 LBA gap）。Task05 的布局结论依然成立：原 `thin_a_layout.propose()` 不兼容真实布局；方向 A 破坏性重建需修改工具/流程；方向 B 尾部缩容的容量和架构限制仍成立。
- `/data`/`/metadata` 的 symlinks 未变：`userdata->sda14`、`metadata->sda11`、`super->sda6`。

### 2.3 回滚后文件系统与加密状态

| 项目 | 官方 ColorOS16 回滚后 |
| --- | --- |
| `/data` 设备 | `/dev/block/dm-69`，slave `sda14`，F2FS，挂载含 `inlinecrypt` |
| `/data` 容量 | 总 479,124,540 KiB；已用约 7,976,888 KiB（2%）；可用约 471,147,652 KiB |
| `/metadata` | `/dev/block/sda11`，F2FS；总 63,488 KiB、已用 35,852 KiB、可用 27,636 KiB（57%） |
| FBE | `fileencryption=aes-256-xts:aes-256-cts:v2+inlinecrypt_optimized+wrappedkey_v0` |
| 元数据加密 | `metadata_encryption=aes-256-xts:wrappedkey_v0`；keydirectory `/metadata/vold/metadata_encryption` |
| `ro.crypto.metadata.enabled` | `true` |

与 Task04 移植版对照：移植版 `/metadata` 80% used（50,412/63,472 KiB）、userdata 224 GiB used；回滚后的 `/metadata` 已重新初始化到 57%，`/data` 只 2%。旧个人数据已不在设备上，用户应自行确认备份完整。`/metadata` 仍包含当前 FBE 元数据/密钥，未来任何分区改动仍必须保护它（或按参考的 metadata2 隔离设计重新规划）。

### 2.4 active slot `_a` 回滚后启动分区哈希（全部与 Task04 不同）

| 分区 | 回滚后官方 SHA-256 |
| --- | --- |
| `boot_a` | `2040c282814d7f3bd9876d182c0f2abc1b61a140bdb63aa60c425e4651493f28` |
| `init_boot_a` | `c8b0ecf25c90658e7b02d61279f2c7bbc84ad2a37240d665fe1bd3d48314a079` |
| `vendor_boot_a` | `7a0a289c8e24242bc3d299048f1027ee44a541668bd2ea92dbd12e2b1d177209` |
| `dtbo_a` | `3757b870734ef9e5db1606c720c8f03e19eed909e906c07ba4b58f6a42488d80` |
| `vbmeta_a` | `d230a1c7f5bb785ec99d292c6abbc67d70f0041fe78273514288c04c994de00d` |
| `vbmeta_system_a` | `7fde18f8f61ab3a1a5d16c1ee07ad8fce7bc923b68359496c60daf9d2f24cfa6` |
| `vbmeta_vendor_a` | `ec878bd3d370ff746a45bf33d35c1fbd1389298391ee27c9fc4671bdb8b78320` |
| `recovery_a` | 未计算（只读大小） |

这 7 个分区都与 Task04 移植 Android17 的哈希不同，证明官方回滚重写了整个 active 启动链；后续比较/恢复不能混用旧镜像。

## 3. Task08：Full LTO + 官方 PGO profile 重建

### 3.1 构建定义

- 源码：同一 `/home/builder/ace2pro-task03` 工作区，基于固定 common f736 / device 30483 / modules de571；保留 Task03C 的 **dm-thin 配置启用 + P2-0001 + P16-0002** 修改，无新增人工源码改动。
- 目标：不再使用 Task03 的 Thin LTO，改为默认 Full LTO，并显式使用官方构建脚本中已有的 PGO profile 路径：
  - `LTO=full`
  - `KERNEL_PGO_FLAG=2`
  - `GKI_KERNEL_PGO_FLAG=2`
  - 命令：`taskset -c 0-11 ./kernel_platform/oplus/build/oplus_build_kernel.sh kalama gki`
- 日志证据：
  - `LTO full` → `Modifying LTO mode to 'full'`
  - `kpgo use profile`
  - `KCFLAGS_PGO=-fprofile-use=/home/builder/ace2pro-task03/kernel_platform/common/pgo-profiles/vmlinux_v1.profdata -Wno-backend-plugin -Wno-profile-instr-unprofiled -Wno-profile-instr-out-of-date`
  - `ARCH_SUPPORTS_PGO_CLANG=y`、`CONFIG_LTO_CLANG_FULL=y`、`CONFIG_DM_THIN_PROVISIONING=y`。
- 这使构建配置向官方运行配置靠近：官方 `/proc/config.gz` 有 `ARCH_SUPPORTS_PGO_CLANG=y`，Task02 的未显式 PGO 构建则没有；本构建通过脚本的 PGO 分支自动选中该符号，并非手改官方源码。

### 3.2 结果

- `/usr/bin/time`：**Exit status 0**，`Elapsed (wall clock) time (h:mm:ss or m:ss): 11:15:45`，最大 RSS **11,339,432 KiB**（约 10.81 GiB）。
- **耗时口径：** 该 wall time 包含按用户要求用 `SIGSTOP` 暂停约 9 小时 37 分的等待时间，不是无停顿性能基准；恢复后链接正常完成，最终退出码 0。
- 开始：2026-12-25 13:27:28 +08:00；结束：2026-12-26 00:43:27 +08:00。
- 最终 config：`CONFIG_LTO_CLANG_FULL=y`、`CONFIG_LTO_CLANG_THIN` 未设置；`CONFIG_ARCH_SUPPORTS_PGO_CLANG=y`、`CONFIG_PGO_CLANG` 未设置；`DM_THIN_PROVISIONING=y` 及 `DM_PERSISTENT_DATA`/`DM_BIO_PRISON`/`DM_BUFIO=y`、`CFI_CLANG=y`、`MODVERSIONS=y`、`F2FS_FS=y`。
- 产物数量：439 `.ko`、5 `.dtb`、16 `.dtbo`、12 `.img`。
- 关键产物（字节数 / SHA-256）：
  - `Image`：54,323,712 bytes / `9ba13c8b43540e4a3b96805495042072065dca52fcf761cd9fef7ce12250708a`
  - `vmlinux`：553,334,088 bytes / `9d221590d98fc3b24150f7517b57d6512aa97c414e14b578a3ba45b160b7a650`
  - `System.map`：`1fb9f1de489f03b5a35f48834edf0f0d69c3154c4892f9c95807a8a7be0bafaa`
  - `Module.symvers`：`2c58cf40c6cef280d619527718ddfe011d2c5e59e971d0d93ff5d5209cd8cc61`
  - `boot.img`：54,329,344 bytes / `97e6c8745f45cc5be686083979ca72f91cd67efa9d273573f6de85ac07fea27b`
  - `vendor_boot.img`：4,935,680 bytes / `bd9b819934aa7052b5f16a5ba7067e69ddff5c3c6017991f182b07b5a289010f`
  - `init_boot.img`：2,048 bytes / `176bb0eeb3bd2b18a1f60d0501c0d80c2c6cfb1114b451df2f1799b58bec942a`
  - `vendor_dlkm.img`：44,265,472 bytes / `3f9607b698ecd487122d7d98fe9fe72fadc3f36275614005aef85008af13c998`
  - `system_dlkm.img`：352,256 bytes / `c51fea999f63ccf210195e941637a60e28aa652710396210c331aaf4dbedb99a`
  - `super.img`：44,736,700 bytes / `ab4e8c80cffc802dae315ee77066882d76ed12b255d355d4b57bd2381f709333`
- 对比 Task03C（Thin LTO）：`Image` 42,269,184 B / `ac264a62…`、`vmlinux` 517,052,592 B / `be368741…`；Full LTO+PGO 的 `Image` 54,323,712 B / `9ba13c8b…`，明显不同，**不能混用启动镜像/模块/KMI 假设**。`gki-info.txt` 哈希两者相同（`6f28adc6…`），但 `Module.symvers`（Thin `f5f03985…` vs Full PGO `2c58cf40…`）不同，详见 [task08-SHA256SUMS.txt](task-08-evidence/task08-SHA256SUMS.txt) 与 Task03 证据。
- 完整构建日志：[task08-build.log.gz](task-08-evidence/task08-build.log.gz)；摘要：[task08-summary.txt](task-08-evidence/task08-summary.txt)；配置：[task08-gki.config.gz](task-08-evidence/task08-gki.config.gz)、[task08-final.config.gz](task-08-evidence/task08-final.config.gz)；产物哈希：[task08-SHA256SUMS.txt](task-08-evidence/task08-SHA256SUMS.txt)。快照目录（WSL，未上传镜像）：`/home/builder/ace2pro-task03-artifacts/full-lto-pgo/`。

## 4. 风险、未验证项与下一步

### 仍未验证 / 风险

- **Task08 镜像从未启动/真机加载**；Full LTO+PGO 编译成功不等于可启动、KMI 兼容或签名/AVB 正确。
- 官方运行内核版本串 `g6333b0dbc8ed` 与实际 Task08 自建版本串不会相同（公开同步 commit vs 内部构建 hash；自建还带 `-dirty`/本地 PGO 差异），不能把版本串不同直接当作失败或匹配成功；需要 KMI/ABI、模块与启动链实证。
- `Module.symvers` 与 Thin LTO/Task02 不同：需要解释是 PGO/Full LTO 改变符号 CRC、还是补丁/配置导致；不应直接推断 module 兼容。
- `init_boot.img` 仅 2,048 bytes；实际官方 `init_boot_a` 有独立系统 ramdisk，`vendor_boot.img` 仅 4.9 MB vs 官方 192 MiB 分区容量（容量本身不等同内容大小）。Task02 已记录 `vendorsetup.sh` 缺失。启动链打包差异尚未解决。
- 无 FBE/wrapped-key、UFS/ICE inline crypto、dm-thin/F2FS 真机运行测试；Task05 主机 lab 只证明机制，不是目标 5.15.180 真机。
- 当前未授权刷机；用户数据虽已回滚清空，仍需完整官方恢复包、备份/恢复演练及布局/安装器独立设计。

### 下一步建议（离线优先）

1. **KMI/ABI/模块对照**：比较 Task08 Full LTO+PGO 的 `Module.symvers`、`gki-info.txt`、`System.map`、内置模块与官方 ColorOS16 实际 `/vendor_dlkm` 的符号/版本线索；确定 `Module.symvers` 变化来源，并在不刷机前提下确认是否需调整 PGO/配置或构建选项。
2. **启动链打包审计**：解释 `init_boot.img` 仅 2,048 B、`vendor_boot` 与实际官方容量的差异，确认缺失 `vendorsetup.sh`/厂商 ramdisk 是打包不完整还是可接受；不能直接拿 Task08 boot/init_boot 去刷。
3. **布局改造**：GPT 已确认与 Task04 相同；当前 `/data` 已空，若用户愿意以本机作为实验机，可继续离线起草方向 A 的完整 GPT/roles 提案、安装器/profile/凭据隔离/恢复流程；仍需独立复核与刷机授权。
4. **可选主机/QEMU 验证**：用 Task08 构建的 arm64 Image 在受控 QEMU/非真机环境验证 dm-thin 内建和启动，但需要合适的 aarch64 rootfs/initramfs；未做。

## 5. 证据索引

- [root-postrollback-audit.txt](task-08-evidence/root-postrollback-audit.txt)（root 状态、bootconfig、启动链哈希、存储/加密）
- [sda-gpt-summary.txt](task-08-evidence/sda-gpt-summary.txt)（回滚后重读，几何与 Task04 一致）
- [task08-summary.txt](task-08-evidence/task08-summary.txt)、[task08-build.log.gz](task-08-evidence/task08-build.log.gz)、[task08-gki.config.gz](task-08-evidence/task08-gki.config.gz)、[task08-final.config.gz](task-08-evidence/task08-final.config.gz)、[task08-SHA256SUMS.txt](task-08-evidence/task08-SHA256SUMS.txt)
- 证据校验：[task-08-evidence/SHA256SUMS](task-08-evidence/SHA256SUMS)
- Task07（无 root 时回滚初读）：[task-07-post-rollback-audit.md](task-07-post-rollback-audit.md)
- Task03（Thin LTO 版）：[task-03-minimal-dmthin-bringup.md](task-03-minimal-dmthin-bringup.md)
