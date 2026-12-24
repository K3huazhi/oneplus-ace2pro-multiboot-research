# OnePlus Ace 2 Pro 多系统启动研究

面向 **OnePlus Ace 2 Pro（PJA110 / `xigua`，SM8550）** 的公开研究记录：评估将 [Android-Ultimate-MultiBoot](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot) 的 dm-thin 双安卓方案迁移到本机 Linux 5.15.180 内核的可行性、补丁兼容性、移植步骤和验证结果。

> **当前状态（2026-12-24）**：已完成可行性、Task 01 静态审计、Task 02 未修改源码基线构建，以及 Task 03 的离线最小增量：启用 dm-thin、编译/链接适配后的 P2-0001 与 P16-0002（均为 Thin LTO 构建，退出码 0），并在独立主机环境跑通 dm-thin + 双 F2FS 卷读写/冷重挂。**目标新镜像尚未启动或真机验证；Android FBE/inline crypto 的运行时路径尚未验证；未连接或操作真机，未刷入任何镜像。** 本仓库中的结论不是可刷机承诺。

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
- **仍需真机/运行验证**：目标新 Image 未启动；P2 的硬件 inline crypto、wrapped-key、FBE 未验证（WSL 主机内核没有对应能力）；P16-0002 未做 metadata 耗尽/故障注入；P16-0005 及 0006～0008 未实施。真机启动、签名/AVB、stock 模块完整性和容量保护验收均未验证。

## 文档导航

| 文档 | 内容 |
| --- | --- |
| [研究进度日志](PROGRESS.md) | 按时间追加的阶段完成记录、证据和未完成任务 |
| [当前状态](STATUS.md) | 阶段状态、下一步入口与验证缺口 |
| [Task 03：dm-thin 最小增量与主机 lab](reports/task-03-minimal-dmthin-bringup.md) | 启用 dm-thin、P2/P16-0002 适配与三次退出 0 构建、产物哈希、主机侧 dm-thin+F2FS 实验及未验证边界 |
| [Task 02：内核基线构建](reports/task-02-kernel-baseline-build.md) | 固定源码/工具链、实际构建命令、配置链、产物清单与 SHA-256、警告及未解决问题 |
| [Task 01：内核补丁静态审计](reports/task-01-kernel-patch-audit.md) | 全部 11 个补丁清单、功能摘要、A/B/C/D 分类、源码差异、风险与下一阶段建议 |
| [Task 00：可行性研究](reports/task-00-feasibility.md) | 设备画像、参考项目证据边界、移植风险与分阶段路线 |

Task 02 的原始证据：[解析后的 manifest](reports/task-02-resolved-manifest.xml)、[基线 .config](reports/task-02-baseline.config)、[产物校验清单](reports/task-02-artifacts.sha256)、[构建日志（gzip）](reports/task-02-build.log.gz)。  
Task 03 的原始证据：[补丁与构建证据目录](reports/task-03-evidence/)、[主机 lab 记录](reports/task-03-evidence/task-03-host-dmthin-lab.log)。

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
