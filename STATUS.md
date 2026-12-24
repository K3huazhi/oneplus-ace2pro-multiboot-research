# 当前研究状态

> 更新时间：2026-12-24（Asia/Shanghai）  
> 当前阶段：Task 03 离线最小增量/主机构建验证已完成；**下一步需要真机只读审计，尚未获准连接设备**。  
> 重要限制：**目标新镜像尚未在 QEMU/真机启动；P2 的硬件 inline crypto/FBE 运行时路径未验证；P16-0002 未做故障注入；未刷入任何镜像，未操作真机。**

## 阶段状态

| 阶段 | 状态 | 产物 / 证据 | 结论与缺口 |
| --- | --- | --- | --- |
| Task 00：可行性与设备画像 | 已完成（桌面） | [可行性研究报告](reports/task-00-feasibility.md) | 解锁资格、真实 GPT、恢复路径仍需实机只读确认 |
| Task 01：补丁静态审计 | 已完成 | [静态审计](reports/task-01-kernel-patch-audit.md) | 11 个补丁分类 A/B/C/D |
| Task 02：未修改源码基线构建 | 已完成 | [基线构建报告](reports/task-02-kernel-baseline-build.md) | Full LTO 官方入口退出 0；基线未启用 dm-thin |
| Task 03：dm-thin 启用、P2/P16-0002 适配与主机 lab | **已完成（离线）** | [Task 03 报告](reports/task-03-minimal-dmthin-bringup.md)；[补丁与构建证据](reports/task-03-evidence/) | A/B/C 三次 Thin LTO 构建均退出 0；主机 dm-thin+F2FS 双卷/冷重挂通过；未启动目标镜像 |
| 下一步：真机只读审计 | **未开始，需要用户连接设备** | 无 | 只读确认解锁/固件/槽位、GPT 布局、stock 启动与模块清单、恢复路径 |
| Full LTO 里程碑重建（可选离线） | 未开始 | 无 | 用默认 Full LTO 重编最终 Task03C 组合 |
| P16-0005 容量反馈的 F2FS 适配 | 未开始 | 无 | 需按目标 F2FS 结构设计；不是首次挂载前提 |
| P16-0006～0008 容量保护实验 | 未移植、第一阶段不启用 | 无 | 即使未来也需按 C 类重写，且参考项目自身未完成闭环 |
| 真机刷入 / 双系统原型 | 未授权、未开始 | 无 | 必须另行确认；不得把编译成功视为可启动 |

## 当前已验证事实

### Task03A（只开启 dm-thin）
- 在 `common` 与 `msm-kernel` 两份 `arch/arm64/configs/gki_defconfig` 各加 `CONFIG_DM_THIN_PROVISIONING=y`。
- 最终配置：`CONFIG_DM_THIN_PROVISIONING=y`、`DM_PERSISTENT_DATA=y`、`DM_BIO_PRISON=y`、`DM_BUFIO=y`、`LTO_CLANG_THIN=y`、`CFI_CLANG=y`、`F2FS_FS=y`；`.config` SHA-256 `206c208f…`。
- `System.map` 含 `dm_thin_insert_block`、`dm_thin_find_block` 等内建符号；官方入口退出 0。
- 最终产物：`Image` 42,269,184 bytes，SHA-256 `5f701b16…`；`vmlinux` SHA-256 `7c3fde02…`。

### Task03B（P2-0001，Thin LTO）
- 两份 `drivers/md/dm-thin.c` 均给 `thin`、`thin-pool` target 加 `DM_TARGET_PASSES_CRYPTO`，版本 1.22.0 → 1.24.0。
- 13:37:38–13:53:27 增量构建退出 0（15:48.52，最大 RSS 6,809,960 KiB）；`dm-thin.o` 编译/重链接成功。
- `Image` SHA-256 `95b9aaa8…`；`Module.symvers` 与 Task03A 相同，符合未新增导出符号的预期。
- **未验证**硬件 inline crypto/FBE/wrapped-key。

### Task03C（P16-0002，Thin LTO）
- 适配参考 P16-0002（仅修一处上下文 `unsigned bucket`），两份内核树的 `dm-thin.c` 与 `dm-transaction-manager.c` 均打入。
- 13:56:15–14:11:10 增量构建退出 0（14:55.45，最大 RSS 6,809,904 KiB）；`dm-thin.o`、`dm-transaction-manager.o` 编译/链接成功。
- 最终 `Image` SHA-256 `ac264a62…`；`vmlinux` SHA-256 `be368741…`。
- **未验证** metadata 耗尽、故障注入、metadata checkpoint 运行时行为。

### 主机侧 dm-thin + F2FS lab（非目标内核）
- 环境：WSL2 主机内核 **6.18.33.2**（不是目标 5.15.180 Image）；加载主机 `dm_thin_pool`、`f2fs` 模块；仅在 `/home/builder/dmthin-lab` 的 64 MiB metadata + 512 MiB data 普通文件/loop 上实验，结束后已清理映射与 loop。
- 两个 thin 卷各自 `mkfs.f2fs`、挂载、写入独立 marker 与 128 MiB 随机数据；卸载重挂正常；B 重挂后哈希一致；`thin_check` 通过；删除映射/池并用同一元数据冷重建后两卷 marker 和文件 SHA-256 完全一致。
- pool 数据块初始 0/512；写入后 284/512。两卷各自 `df` 可用约 280.9 MB，而池只剩约 228 MiB，显示逻辑余量未反映共享物理余量。
- 脚本：[scripts/task-03-host-dmthin-lab.sh](scripts/task-03-host-dmthin-lab.sh)；日志：[reports/task-03-evidence/task-03-host-dmthin-lab.log](reports/task-03-evidence/task-03-host-dmthin-lab.log)。
- **未覆盖**目标 5.15.180 内核、OnePlus UFS/ICE、硬件 inline crypto/FBE、真机启动；WSL 内核无 FS_ENCRYPTION_INLINE_CRYPT。

### 构建方式与基线保护
- Task03 全部使用 **`LTO=thin`**（通过环境变量；`oplus_build_kernel.sh` 只转发前两个参数，第三参数 `thin` 不会生效）。不是 Task 02 的 Full LTO。
- Task 02 基线 `/home/builder/ace2pro-build` 未被修改，其 `Image` SHA-256 仍为 `1647eea2…`。
- 独立工作区 `/home/builder/ace2pro-task03`；最终跟踪源码有意改动仅两处配置/两份 dm-thin/两份 transaction-manager（均在 common 与 msm-kernel 各一份）。官方打包脚本临时删除的 `Android.mk` 每次均已恢复。
- Task03A 初始 Thin LTO 曾因执行中断在设备模块阶段停下，随后续跑完成；Task03B/C 为同一工作区的增量构建。因此耗时是续跑/增量值，不是从零干净性能基准。

## 尚未解决 / 未验证

- 目标 Image 从未启动；AVB/签名、init_boot/vendor_boot/dtbo、KMI 加载、真机功能均未验证。
- P2 运行时 inline crypto、wrapped-key、FBE、keyslot 行为未验证。
- P16-0002 运行时间/故障路径未验证；未做空间压力或池满实验。
- 缺 `vendor/oplus/kernel/prebuilt/vendorsetup.sh`（Task 02 遗留）；无同版本 stock 模块/启动链对照。
- 仅 Thin LTO；未用默认 Full LTO 重编 Task03C。没有第二次独立干净重建。
- P16-0003/0004/0005 未应用；P16-0006～0008 未移植。

## 下一步（需要用户连接真机，但只读）

下一步进入**真机只读审计**；不会自行连接。需要用户明确配合的事项：

1. 确认本机型号/地区版、当前固件、槽位、Bootloader 是否已官方解锁/可申请；若仍锁定则停止。
2. 只读读取/记录当前 GPT 布局（不写入），核对 `super`、`userdata`、`metadata` 等关系。
3. 只读记录 stock 启动镜像、模块清单与哈希，对照本次构建；确认恢复路径。

**在只读审计和后续明确授权前，不刷入本阶段任何镜像。**
