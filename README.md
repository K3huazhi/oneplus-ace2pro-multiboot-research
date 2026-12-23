# OnePlus Ace 2 Pro 多系统启动研究

面向 **OnePlus Ace 2 Pro（PJA110 / `xigua`，SM8550）** 的公开研究记录：评估将 [Android-Ultimate-MultiBoot](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot) 的 dm-thin 双安卓方案迁移到本机 Linux 5.15.180 内核的可行性、补丁兼容性、移植步骤和验证结果。

> **当前状态（2026-12-23）**：已完成可行性与 Task 01 静态补丁审计。**尚未编译内核、未合并移植补丁、未连接或操作真机。** 本仓库中的结论不是可刷机承诺。

## 当前结论

- **有条件可行，属于源码级研究/移植课题，不是现成安装包。** 详细依据见 [Task 00 可行性研究报告](reports/task-00-feasibility.md)。
- 参考项目共 **11 个内核补丁**：`kernel/patches/` 下 8 个是通用/DM/F2FS 补丁，`devices/xiaomi/dada/kernel/` 下 3 个是参考 ROM 兼容补丁。完整清单、功能和源码位置见 [Task 01 内核补丁审计](reports/task-01-kernel-patch-audit.md)。
- 对 OnePlus 5.15.180 的静态分类：
  - **A（小适配后可回移）**：P2-0001、P16-0002、P16-0004。
  - **B（需按目标 F2FS/DM 源码修改）**：P16-0005。
  - **C（若未来启用需重新设计/重写）**：P16-0006、P16-0007、P16-0008，均为容量保护实验，第一阶段不启用。
  - **D（第一阶段舍弃）**：P1-0001、P10-0002、P16-0001、P16-0003，为参考 Android 17/OS4 兼容层或非功能标记。
- **最小内核动作**：开启目标 5.15.180 的 `CONFIG_DM_THIN_PROVISIONING`（当前公开配置片段未启用）；若要验证 Android 正常 FBE/wrapped-key 数据路径，再加 P2-0001 的 dm-thin inline crypto 透传标志。P16-0002 应尽早加入以强化 metadata 接近耗尽时的处理。
- **未验证**：所有 A/B/C/D 判断都没有经过编译、链接、模块加载或真机验证。参考项目的容量保护实验自身也未完成整核构建和池满安全验收。

## 文档导航

| 文档 | 内容 |
| --- | --- |
| [研究进度日志](PROGRESS.md) | 按时间追加的阶段完成记录、证据和未完成任务 |
| [当前状态](STATUS.md) | 阶段状态、下一步入口与验证缺口 |
| [Task 01：内核补丁静态审计](reports/task-01-kernel-patch-audit.md) | 全部 11 个补丁清单、功能摘要、A/B/C/D 分类、源码差异、风险与下一阶段建议 |
| [Task 00：可行性研究](reports/task-00-feasibility.md) | 设备画像、参考项目证据边界、移植风险与分阶段路线 |

## 固定源码基线

| 对象 | 仓库 | 固定提交 |
| --- | --- | --- |
| 参考框架 | [Blue-ISE/Android-Ultimate-MultiBoot](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot) | `ab54658943cc2153807545f6e788fd965a045b94` |
| 参考实现 | [Blue-ISE/Xiaomi15-MultiOS](https://github.com/Blue-ISE/Xiaomi15-MultiOS) | `7851c7398247550e952bc250b914abd60b83215f` |
| 目标公共内核 | [OnePlusOSS/android_kernel_common_oneplus_sm8550](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550)，分支 `oneplus/sm8550_b_16.0.0_ace_2_pro` | `f73647f94c84f5eabcaa00500594e152a29a4d38`（Linux 5.15.180） |
| 目标设备配置（辅助） | [OnePlusOSS/android_kernel_oneplus_sm8550](https://github.com/OnePlusOSS/android_kernel_oneplus_sm8550)，同分支系列 | `30483bd5380464b2fcdec9d5002ba4e4086620a0` |

本仓库只发布研究记录、审计报告和以后产生的原创补丁/记录；不上传 ROM、厂商固件、设备镜像、密钥或真机私有数据。

## 范围与安全边界

**在范围内**：公开源码与文档的静态研究；补丁迁移评审；在另行获准且安全条件具备后进行的隔离构建/主机实验记录。

**不在当前范围**：修改参考项目或 OnePlus 官方仓库；未经备份和恢复演练操作真机；写入 GPT/userdata/super；绕过 Bootloader 解锁政策；把实验性容量保护当作已验收功能。

## 更新约定

- 每个阶段在 `reports/` 下生成独立报告，例如 `task-01-kernel-patch-audit.md`。
- 每次完成阶段工作后，先更新 [PROGRESS.md](PROGRESS.md) 与 [STATUS.md](STATUS.md)，再提交并推送。
- 记录必须区分：**已读源码、静态判断、已编译、已在隔离环境运行、已在真机验证**；不得把后四项混写。
- 日期使用 Asia/Shanghai（UTC+8）；关键结论附带固定提交 hash、源文件路径和函数/位置。
