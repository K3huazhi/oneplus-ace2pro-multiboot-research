# 当前研究状态

> 更新时间：2026-12-23（Asia/Shanghai）  
> 当前阶段：Task 02 未修改源码基线构建已完成；Task 03 尚未开始。  
> 重要限制：**基线构建成功不等于真机可启动；尚未移植任何多系统补丁，未刷入任何镜像，未连接或操作真机。**

## 阶段状态

| 阶段 | 状态 | 产物 / 证据 | 结论与缺口 |
| --- | --- | --- | --- |
| Task 00：可行性与设备画像 | 已完成（桌面研究） | [可行性研究报告](reports/task-00-feasibility.md) | 桌面结论；解锁资格、真实 GPT、恢复路径仍需实机确认 |
| Task 01：内核补丁静态兼容性审计 | **已完成** | [内核补丁静态审计](reports/task-01-kernel-patch-audit.md) | 参考 11 补丁 SHA-256 全匹配；分类 A/B/C/D；补丁本身未编译/运行 |
| Task 02：目标内核基线构建与配置验证 | **已完成** | [基线构建报告](reports/task-02-kernel-baseline-build.md)；[manifest](reports/task-02-resolved-manifest.xml)；[基线 .config](reports/task-02-baseline.config)；[产物校验](reports/task-02-artifacts.sha256) | 独立 WSL2 Ubuntu 22.04 实际构建退出 0；约 1:04:09；生成 Image/vmlinux/439 个 ko/DTB/DTBO 与镜像；尚未真机验证 |
| Task 03：P2 / P16-0002 小范围适配与编译验证 | 未开始 | 无 | 需要先决定是否开启配置/补丁实验；不得把静态 A 类当运行成功 |
| Task 04：P16-0005 容量反馈的 F2FS 5.15 适配设计 | 未开始 | 无 | 按目标 F2FS 枚举、statfs、sysfs 结构适配；不是首次挂载前提 |
| Task 05：隔离的 dm-thin/F2FS 主机实验 | 未开始 | 无 | 仅隔离文件或受控测试环境；不得在手机写满池 |
| 真机写入 / 双系统原型 | 未授权、未开始 | 无 | 必须另行确认专用设备、备份恢复、解锁资格与风险记录 |

## 当前已验证事实

- **基线可按官方入口构建。** Windows 原生缺少所需 Linux 工具链；使用独立 WSL2 Ubuntu 22.04.5（内核 6.18.33.2 WSL2，12 GB RAM 上限 + 24 GB swap）成功。
- 固定源码：公共内核 `f73647f94c84f5eabcaa00500594e152a29a4d38`（5.15.180）、设备内核/配置 `30483bd5380464b2fcdec9d5002ba4e4086620a0`、modules/devicetree `de57127e10013d7269e791b43b8fce6718896e70`；官方构建清单 `9429a781afe67f89689269575937bb457ca158d2` 中的 `oneplus_ace2_pro_b.xml`。未擅自更换基线。
- 实际命令：`taskset -c 0-11 ./kernel_platform/oplus/build/oplus_build_kernel.sh kalama gki`；默认 Full LTO；退出码 **0**。
- 产物位于 WSL `/home/builder/ace2pro-build/out/dist`（约 1.4 GiB）与 `device/qcom/kalama-kernel/` 等；包含 `Image`、`vmlinux`、439 个 `.ko`、5 个 `.dtb`、16 个 `.dtbo`、`xigua-22851-dtbo.img` 等。未上传/刷入真机。
- **基线最终 `.config` 明确 `# CONFIG_DM_THIN_PROVISIONING is not set`**（SHA-256 `c43f104d…`）；因此 dm-thin 需要后续配置变更并重新构建。
- 最终版本串：`5.15.180-android13-8-o-gf73647f94c84`；vmlinux BuildID 前缀 `1ce55c77…`。
- 源码侧：构建后三个 OnePlus 工作树 `HEAD` 未变；官方打包脚本临时删除了两个跟踪的 `Android.mk`，已从固定提交恢复，最终已跟踪文件干净。没有手工编辑/补丁官方源码。

## 已知构建限制与未决问题

- 固定公开 modules 分支中缺少 `vendor/oplus/kernel/prebuilt/vendorsetup.sh`，官方脚本 `source` 失败但继续，退出码仍为 0；是否遗漏厂商预编译设置/模块未知。
- `init_boot.img` 仅 2,048 字节；`super.img` 只包含 `vendor_dlkm` 和 `system_dlkm`；`vendor_boot.img`、`dtbo.img` 与 OnePlus stock 的适配性、签名/AVB/启动均未验证。
- 只进行了 **一次** 从零干净构建；位级可重复性和二次重建未验证。
- 构建有非致命警告：较新 `ld.lld` 报若干栈帧超限（`proc_stune_boost_read` 等）、若干非目标项目 DTB overlay 合并警告、重复 `horae_shell_temp.ko` 等；未逐一证明不影响真机功能。
- Full LTO 资源占用高：最大 RSS 约 10.52 GiB，观察到的 swap 峰值约 13 GiB，墙钟约 64 分钟。

## 下一步入口（未执行）

Task 03 及之后均未开始。若继续，建议：

1. 另立工作树/独立输出，基于本次基线 `.config` 和构建证据做最小差分实验；先评估开启 `CONFIG_DM_THIN_PROVISIONING` 对配置与重建的影响（本阶段未执行）。
2. 继续确认 `vendor/oplus/kernel/prebuilt/vendorsetup.sh` 的官方来源与是否需要，先不要声称当前产物等同官方出厂内核。
3. 将基线产物与同版本 stock 模块/启动镜像作只读对照；在此之前不刷写。
4. 若进入补丁阶段，只先研究 Task 01 的 A 类范围，并继续区分“已编译”“已加载”“真机可用”。
