# OnePlus Ace 2 Pro 多系统启动研究

面向 **OnePlus Ace 2 Pro（PJA110 / `xigua`，SM8550）** 的公开研究记录：评估将 [Android-Ultimate-MultiBoot](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot) 的 dm-thin 双安卓方案迁移到本机 Linux 5.15.180 内核的可行性、补丁兼容性、移植步骤和验证结果。

> **当前状态（2026-12-25）**：用户已将设备从第三方移植 ColorOS17 回滚到官方 **ColorOS16 `PJA110_16.0.3.500(CN01)`**；只读复核确认 Bootloader 为 orange/已解锁、当前无 root、/data 经回滚清空至约 2% 使用。官方运行内核为 `5.15.180-android13-8-o-01176-g6333b0dbc8ed`（内部构建 hash），公开 common `f736…`/modules `de571…` 的同步提交消息明确对应 `PJA110_16.0.3.500(CN01)`；官方 GKI 配置与 Task02 GKI 配置仅 2 项差异，源码对应关系大幅增强。**仍不能直接刷 Task03（Thin LTO/启动链未验证）；下一步为离线 Full LTO 重建与 KMI/模块对照。** 回滚前只读审计见 [Task04](reports/task-04-device-readonly-audit.md)，回滚后复核见 [Task07](reports/task-07-post-rollback-audit.md)。

> **2026-12-26 更新（Task08）**：用户开放 root ADB 后完成回滚后只读复核：GPT 与 Task04 几何完全一致、`/metadata` 57% used、`/data` 2% used；官方 active 启动链哈希全部更新。离线 **Full LTO + 官方 PGO profile** 重新构建 Task03C 组合（dm-thin+P2+P16-0002）成功，退出码 0；生成 Full LTO `Image`（54,323,712 B，`9ba13c8b…`）与 439 个 `.ko`。详见 [Task08 报告](reports/task-08-root-audit-and-full-lto-pgo.md)。**仍不可直接刷机**：KMI/模块/启动链与布局/恢复验证未完成。

> **2026-12-26 更新（Task09）**：KMI 导出符号对照结果良好——Task02 与 Task08 的 `Module.symvers` **逐字节相同**（`2c58cf40…`，10,834 行），Task03C 仅 46 行顺序不同、符号/CRC 全部一致；PGO/Full LTO+dm-thin/P2/P16 未改变导出 KMI。**但发现两个打包阻断：** 官方 `/vendor_dlkm` 有 386 个 `.ko`，Task08 out/dist 439 个，交集仅 292（官方独有 94 个含 camera/msm_drm/msm_kgsl/音频/WLAN/rmnet 等；Task08 独有 147 个旧配置模块），官方模块 vermagic 为 `…gdc4a4a133fda`，Task08 为 `…g30483bd53804-dirty`；且 Task08 `init_boot.img` 只有 2,048 B，是 `header_version=0`、kernel/ramdisk 均为 0 的最小空头，根因是 GKI ramdisk/header 参数未进入 mkbootimg。**仍不可刷机。** 详见 [Task09 报告](reports/task-09-kmi-and-boot-chain-audit.md)。

> **2026-12-27 更新（Task10）**：已离线复盘 Test1 临时启动失败。原 `boot-test1.img` 仅 54,329,344 B、`os_version=0`、无 AVB footer，而官方 boot 是 201,326,592 B、`os_version=0x1a0001a2` 带 OEM AVB footer；`fastboot boot` 失败后槽位变为 b（VAB 仅有 A 可用），单刷 boot_a/init_boot_a 未恢复，最终由用户完整恢复。已离线重打的 **Test1.1** `boot-test1.1.img`（201,326,592 B，SHA256 `023c024f…`）header 与 stock 仅差 kernel_size，含 OPlus testkey AVB footer；**未真机验证，不再操作手机**。详见 [Task10 排错报告](reports/task-10-test1-boot-postmortem.md)。

> **2026-12-27 更新（Task11）**：离线从官方 `vendor_dlkm.img` 提取全部 386 个 stock `.ko`，解析 23,993 条导入 CRC。**22,997 条内核导出符号与 Task08 `Module.symvers` CRC 全部一致（0 不匹配）**；其余 996 条（568 符号）全部由 stock vendor 模块自身互相提供，0 条无法解析。→ 保留官方 stock `vendor_dlkm`、仅替换内核 boot 的 Test1.1 路线在导入 CRC/KMI 层面兼容；但 boot 格式/AVB/testkey、VAB 恢复、FBE 运行仍未真机验证。详见 [Task11 报告](reports/task-11-official-module-kmi-check.md)。

## 当前结论

- **有条件可行，属于源码级研究/移植课题，不是现成安装包。** 详细依据见 [Task 00 可行性研究报告](reports/task-00-feasibility.md)。
- 参考项目共 **11 个内核补丁**：`kernel/patches/` 下 8 个是通用/DM/F2FS 补丁，`devices/xiaomi/dada/kernel/` 下 3 个是参考 ROM 兼容补丁。完整清单、功能和源码位置见 [Task 01 内核补丁审计](reports/task-01-kernel-patch-audit.md)。
- 对 OnePlus 5.15.180 的静态分类：
  - **A（小适配后可回移）**：P2-0001、P16-0002、P16-0004。
  - **B（需按目标 F2FS/DM 源码修改）**：P16-0005。
  - **C（若未来启用需重新设计/重写）**：P16-0006、P16-0007、P16-0008，均为容量保护实验，第一阶段不启用。
  - **D（第一阶段舍弃）**：P1-0001、P10-0002、P16-0001、P16-0003，为参考 Android 17/OS4 兼容层或非功能标记。
- **基线构建已验证**：官方 `oplus_build_kernel.sh kalama gki` 在 WSL2 Ubuntu 22.04 中以 Full LTO 成功退出 0（约 1:04:09），获得 `Image`、`vmlinux`、439 个 `.ko`、DTB/DTBO 及打包镜像。**最终 `.config` 明确为 `# CONFIG_DM_THIN_PROVISIONING is not set`**，详见 [Task 02 基线构建报告](reports/task-02-kernel-baseline-build.md)。构建成功不等于真机可启动。
- **最小内核增量已在独立工作区离线编译通过**：`CONFIG_DM_THIN_PROVISIONING=y` 启用后 `System.map` 确认内建 dm-thin 符号；随后加入 P2-0001 的 `DM_TARGET_PASSES_CRYPTO` 标志与 P16-0002 的 metadata 可靠性补丁，三次构建/链接/打包均退出 0。详见 [Task 03 最小增量报告](reports/task-03-minimal-dmthin-bringup.md)。
- **主机侧机制验证通过**：在 WSL 主机内核（6.18，不是目标 5.15.180 Image）上用两个 regular-file 后端 thin 卷分别格式化/挂载/写入 F2FS，数据互不混淆；卸载、`thin_check`、冷态重建后校验值一致。两卷各自仍报告约 280.9 MB 空闲而池只剩约 228 MiB，说明容量反馈尚未解决。
- **真机只读审计发现三个硬门槛**（详见 [Task 04 审计报告](reports/task-04-device-readonly-audit.md)）：
  1. 设备实际为 Android 17（`PJA110_17.0.2.301(CN01)`），内核 `5.15.180-android13-8-o-01179-g408877dae2c9` / Full LTO；公开 OnePlusOSS 分支最新为 `b_16.0.0`（`f73647f94c84`），未见 Android 17 分支。运行内核也没有启用 `CONFIG_DM_THIN_PROVISIONING`，其余 FBE/inline crypto/F2FS 关键配置已启用。
  2. Bootloader 实际处于 **orange（解锁）**：`/proc/bootconfig` 给出 `androidboot.verifiedbootstate="orange"`；`getprop` 的 `green` / `flash.locked=1` 与低层 bootconfig 矛盾，且 root 环境含完整性伪装模块，不能据此认定未解锁。本次未重启到 fastboot。
  3. GPT（`/dev/block/sda`，4096-byte LBA）共 14 个分区、从 LBA 6 到 123812858 **无空闲空间**；`super` 之后是 vbmeta/metadata/rawdump/splash_odm 等 7 个分区，`userdata`（LBA 4031212–123812858，约 456.93 GiB，已用约 224 GiB）不是紧邻 super。参考 `storage/thin_a_layout.py` 的 `se+1==us` 条件直接失败，且其布局声明需要重建数据。
- **Task 05 匹配源码与布局结论**（见 [Task 05 报告](reports/task-05-source-and-layout.md)）：
  - 2026-12-24 23:11 +08:00 复查 OnePlusOSS 三个 sm8550 仓库公开分支仍为 12/19/19 个、最新均为 `b_16.0.0_*`，没有 Android17/`b_17` 分支；`kernel_manifest` sm8550 仍 `9429a781afe6`。公开来源中仍未找到实际内核 `g408877dae2c9` 的匹配源码。
  - 参考布局硬编码 `se+1==us and ue==last`；真实 GPT 差值 90,340 LBA，且工具声明 `requires_data_recreation=True`；参考 README/PORTING 明确“不能直接刷机”“无损迁移/完整安装流程未覆盖”，OnePlus 目录是待贡献。
  - **保留现有数据尾部缩容**只在 WSL 普通文件/loop 验证了 f2fs-tools v1.16.0：1 GiB（400 MiB随机数据）缩到 768/704/512 MiB 均 `resize_exit=0`、`fsck_exit=0`、重挂后 SHA-256 一致；fsck 有告警，非真机验证。真实 GPT 算术：保留 320 GiB userdata 时最大 pool 约 **134.8672 GiB**，保留 384 GiB 时仅 70.8672 GiB；不能保留现有数据又照搬参考 440 GiB pool，且 stock A 不在共享池，需新架构。
  - **破坏性重建**：若 super 不扩张，可改从旧 userdata 起点排 roles；440 GiB pool +1 GiB thin_meta+64 MiB metadata2+1 GiB reserve（+可选8 GiB backup示例）数值上能放入456.93 GiB范围，但会清空现有约224 GiB数据，且 super 15 GiB是否足够双系统未知。
- **仍需真机/运行验证**：目标新 Image 未启动；P2 的硬件 inline crypto、wrapped-key、FBE 未验证（WSL 主机内核没有对应能力）；P16-0002 未做 metadata 耗尽/故障注入；P16-0005 及 0006～0008 未实施。真机启动、签名/AVB、stock 模块完整性和容量保护验收均未验证。**当前设备的 `init_boot_a` 含约 2.86 MB ramdisk，而 Task02/03 打包的 `init_boot.img` 仅 2,048 bytes；不得用现有构建覆盖真机启动链。**

## 文档导航

| 文档 | 内容 |
| --- | --- |
| [研究进度日志](PROGRESS.md) | 按时间追加的阶段完成记录、证据和未完成任务 |
| [当前状态](STATUS.md) | 阶段状态、下一步入口与验证缺口 |
| [Task 04：真机只读审计](reports/task-04-device-readonly-audit.md) | 实机 Android17/内核/root 状态、真实 GPT、active slot 启动链哈希、与 Task02/03 的基线差异与暂停写入结论 |
| [Task 05：匹配源码排查与真实 GPT 布局改造](reports/task-05-source-and-layout.md) | OnePlusOSS 分支复查、参考布局约束、真实 GPT 容量算术、F2FS 1.16 主机离线缩容实验、两种方向及限制 |
| [Task 06：回滚官方 ColorOS 16 选项](reports/task-06-rollback-option.md) | 移植版 ColorOS17 与官方源码基线关系、目标固件 `PJA110_16.0.3.500(CN01)` 的提交对应、回滚验证与风险/前置条件 |
| [Task 03：dm-thin 最小增量与主机 lab](reports/task-03-minimal-dmthin-bringup.md) | 启用 dm-thin、P2/P16-0002 适配与三次退出 0 构建、产物哈希、主机侧 dm-thin+F2FS 实验及未验证边界 |
| [Task 02：内核基线构建](reports/task-02-kernel-baseline-build.md) | 固定源码/工具链、实际构建命令、配置链、产物清单与 SHA-256、警告及未解决问题 |
| [Task 01：内核补丁静态审计](reports/task-01-kernel-patch-audit.md) | 全部 11 个补丁清单、功能摘要、A/B/C/D 分类、源码差异、风险与下一阶段建议 |
| [Task 00：可行性研究](reports/task-00-feasibility.md) | 设备画像、参考项目证据边界、移植风险与分阶段路线 |

Task 02 的原始证据：[解析后的 manifest](reports/task-02-resolved-manifest.xml)、[基线 .config](reports/task-02-baseline.config)、[产物校验清单](reports/task-02-artifacts.sha256)、[构建日志（gzip）](reports/task-02-build.log.gz)。  
Task 03 的原始证据：[补丁与构建证据目录](reports/task-03-evidence/)、[主机 lab 记录](reports/task-03-evidence/task-03-host-dmthin-lab.log)。  
Task 04 的脱敏证据：[真机属性与内核摘要](reports/task-04-evidence/device-identity.txt)、[真实 GPT 分区表](reports/task-04-evidence/sda-gpt-summary.txt)、[实际 GKI 配置](reports/task-04-evidence/device-gki-config.gz)、[active slot 启动链哈希](reports/task-04-evidence/boot-chain-active-slot.txt)。  
Task 05 的证据：[源码可获取性](reports/task-05-evidence/source-availability.txt)、[布局容量算术](reports/task-05-evidence/layout-scenarios.txt)、[F2FS 1.16 缩容实验记录](reports/task-05-evidence/f2fs-tools-1.16-provenance.txt)、[证据校验](reports/task-05-evidence/SHA256SUMS)。

## 固定源码基线

| 对象 | 仓库 | 固定提交 |
| --- | --- | --- |
| 参考框架 | [Blue-ISE/Android-Ultimate-MultiBoot](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot) | `ab54658943cc2153807545f6e788fd965a045b94` |
| 参考实现 | [Blue-ISE/Xiaomi15-MultiOS](https://github.com/Blue-ISE/Xiaomi15-MultiOS) | `7851c7398247550e952bc250b914abd60b83215f` |
| 目标公共内核 | [OnePlusOSS/android_kernel_common_oneplus_sm8550](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550)，分支 `oneplus/sm8550_b_16.0.0_ace_2_pro` | `f73647f94c84f5eabcaa00500594e152a29a4d38`（Linux 5.15.180） |
| 目标设备内核/配置 | [OnePlusOSS/android_kernel_oneplus_sm8550](https://github.com/OnePlusOSS/android_kernel_oneplus_sm8550)，同分支系列 | `30483bd5380464b2fcdec9d5002ba4e4086620a0` |
| 官方构建清单（Task 02 辅助） | [OnePlusOSS/kernel_manifest](https://github.com/OnePlusOSS/kernel_manifest)，分支 `oneplus/sm8550` | `9429a781afe67f89689269575937bb457ca158d2`；Ace 2 Pro 清单 `oneplus_ace2_pro_b.xml` |
| 模块/设备树源码（Task 02 辅助） | [OnePlusOSS/android_kernel_modules_and_devicetree_oneplus_sm8550](https://github.com/OnePlusOSS/android_kernel_modules_and_devicetree_oneplus_sm8550)，同分支系列 | `de57127e10013d7269e791b43b8fce6718896e70` |

本仓库只发布研究记录、审计报告和以后产生的原创补丁/记录；不上传 ROM、厂商固件、设备镜像、密钥或真机私有数据。

## 范围与安全边界

**在范围内**：公开源码与文档的静态研究；补丁迁移评审；在另行获准且安全条件具备后进行的隔离构建/主机实验记录。

**不在当前范围**：修改参考项目或 OnePlus 官方仓库；未经备份和恢复演练操作真机；写入 GPT/userdata/super；绕过 Bootloader 解锁政策；把实验性容量保护当作已验收功能。

## 更新约定

- 每个阶段在 `reports/` 下生成独立报告，例如 `task-01-kernel-patch-audit.md`。
- 每次完成阶段工作后，先更新 [PROGRESS.md](PROGRESS.md) 与 [STATUS.md](STATUS.md)，再提交并推送。
- 记录必须区分：**已读源码、静态判断、已编译、已在隔离环境运行、已在真机验证**；不得把后四项混写。
- 日期使用 Asia/Shanghai（UTC+8）；关键结论附带固定提交 hash、源文件路径和函数/位置。
