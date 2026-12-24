# 研究进度日志

> 约定：只追加已实际发生的事实；明确区分静态阅读、编译、隔离运行与真机验证。日期为 Asia/Shanghai（UTC+8）。

## 2026-12-23 — 研究仓库建立，Task 00 / Task 01 归档

**状态：** Task 00 可行性桌面研究完成；Task 01 内核补丁静态兼容性审计完成。未进行编译或真机操作。

**仓库：** 公开研究仓库 <https://github.com/K3huazhi/oneplus-ace2pro-multiboot-research> 已建立；初始提交 `1e7bc98c870eeff07148d39db333ac29027f6848` 推送至 `main`。

### 已完成

1. 完成 [OnePlus Ace 2 Pro 双安卓多系统可行性研究](reports/task-00-feasibility.md)：设备/内核/ROM 生态画像、参考项目证据边界、关键门槛与分阶段路线。
2. 完成 [Task 01：内核补丁静态兼容性审计](reports/task-01-kernel-patch-audit.md)：
   - 固定参考项目 `ab54658943cc2153807545f6e788fd965a045b94`、参考实现 `7851c7398247550e952bc250b914abd60b83215f`。
   - 固定 OnePlus 公共内核提交 `f73647f94c84f5eabcaa00500594e152a29a4d38`（Linux 5.15.180，分支 `oneplus/sm8550_b_16.0.0_ace_2_pro`）；辅助读取设备配置提交 `30483bd5380464b2fcdec9d5002ba4e4086620a0`。
   - 读取参考项目全部 11 个内核补丁（`kernel/patches/` 8 个 + `devices/xiaomi/dada/kernel/` 3 个），11 个补丁 SHA-256 逐一与 `device.json` 核对匹配。
   - 阅读参考 `ARCHITECTURE.md`、`PORTING.md`、`storage-protection.md`、`VERIFICATION.md` 及 `README.md`。
   - 阅读目标 `drivers/md/dm-thin.c`、`dm-thin-metadata.c`、`persistent-data/dm-transaction-manager.c`、`dm-table.c`、`dm-core.h`、`include/linux/device-mapper.h`、`fs/f2fs/` 相关文件、Kconfig/Makefile 和 GKI 配置片段。
   - 对通用补丁做只读 `git apply --check` 辅助比对，并在临时一次性副本统计 hunk 失配；没有写入参考仓库或 OnePlus 源码树。
   - 形成 A/B/C/D 分类：A = P2-0001、P16-0002、P16-0004；B = P16-0005；C = P16-0006、P16-0007、P16-0008；D = P1-0001、P10-0002、P16-0001、P16-0003。
   - 结论：严格最小内核动作是启用 `CONFIG_DM_THIN_PROVISIONING`；正常 FBE/wrapped-key 路径需加 P2-0001；P16-0002 应尽早加入；P16-0005 是容量反馈、非首次挂载前提；0006～0008 为未验收的容量保护实验，第一阶段不启用。

### 验证范围

- **已做：** 固定提交下的文本/源码静态分析；补丁清单完整性及 SHA-256 校验；URL 可达性检查。
- **未做：** 未编译内核或模块；未链接、未加载；未运行任何 F2FS/dm-thin/inline crypto 测试；未连接、读取或操作任何真机；未写入 GPT/userdata；未修改任何参考仓库或 OnePlus 官方仓库。

### 仍未解决

- 目标最终内核 `.config` 是否在某些私有片段中启用 dm-thin（公开片段未见启用，不可绝对断言出厂内核）。
- P2-0001 在目标 OnePlus UFS/FBE wrapped-key 环境下的真实 inline crypto 行为（需区分软件 fallback）。
- P16-0005 的 F2FS 5.15 适配细节、DM 内部接口并发语义及完整编译结果。
- P16-0004 的 metadata reserve 数值需按 OnePlus 池几何重算，不能照搬 32 MiB/440 GiB 参考配置。
- 真机 Bootloader 解锁资格、真实 GPT、恢复能力、Virtual A/B 与凭据隔离均仍需单独审计。

### 下一步

Task 02 及之后均**未开始**。若继续，先做未修改 5.15.180 内核的独立基线构建/配置验证，再考虑小范围适配 A 类补丁；详见 [STATUS.md](STATUS.md) 与 Task 01 报告第 8 节。本记录不构成启动第二阶段或真机操作的授权。

## 2026-12-23 — Task 02 未修改源码基线构建完成

**状态：** 已实际完成 Linux 5.15.180（OnePlus Ace 2 Pro / `kalama`）的未修改源码基线构建和官方打包步骤。**未移植任何 Task 01 补丁，未修改官方源码，未刷入/连接/操作真机。**

### 实际完成

1. 阅读官方构建链：`OnePlusOSS/kernel_manifest` 的 `oneplus/sm8550` 分支提交 `9429a781afe67f89689269575937bb457ca158d2`，使用 Ace 2 Pro 清单 `oneplus_ace2_pro_b.xml`；官方 README 入口为 `./kernel_platform/oplus/build/oplus_build_kernel.sh kalama gki`。
2. 环境：Windows 11 原生环境缺少 make/clang/gcc/ld.lld/bazel/java，官方脚本依赖 bash/Linux 符号链接/Linux ELF 预编译工具链；建立独立 WSL2 Ubuntu 22.04.5 环境（`Ubuntu-Ace2Pro`，Linux 6.18.33.2 WSL2，12 GB 配置内存 + 24 GB swap，镜像网络），安装 Ubuntu 构建依赖；worktree 位于 WSL `/home/builder/ace2pro-build`。这部分只属于环境准备。
3. 用固定清单 `repo sync`（退出 0，22:11:56–22:19:40）同步 16 个仓库。验证公共内核 = `f73647f94c84f5eabcaa00500594e152a29a4d38`、设备内核/配置 = `30483bd5380464b2fcdec9d5002ba4e4086620a0`、modules/devicetree = `de57127e10013d7269e791b43b8fce6718896e70`；并记录 13 个 CodeLinaro 工具链/构建依赖提交，见 [解析后的 manifest](reports/task-02-resolved-manifest.xml)。
4. 实际执行命令（在 `/home/builder/ace2pro-build`）：`taskset -c 0-11 ./kernel_platform/oplus/build/oplus_build_kernel.sh kalama gki`；默认 Full LTO（未传 LTO 覆盖），用 `/usr/bin/time -v` 记录。开始 22:20:51，结束 23:25:00（Asia/Shanghai），退出码 **0**，墙钟 **1:04:09**，最大 RSS **11,030,676 KiB**；全 LTO 链接期间观察到 WSL swap 使用最高约 13 GiB。
5. 配置/编译/链接/打包均已实际完成：
   - GKI 与最终设备 `.config` 已生成；最终 `out/dist/.config`、`out/msm-kernel/.config`、设备 dist `.config` SHA-256 一致为 `c43f104db55808cf6a9cb39b32b363ff47de69da8c1d12cbb5e483fb59778459`。
   - 最终 `.config` 明确 **`# CONFIG_DM_THIN_PROVISIONING is not set`**；`CONFIG_F2FS_FS=y`、`CONFIG_BLK_DEV_DM=y`、`CONFIG_BLK_INLINE_ENCRYPTION=y`、`CONFIG_FS_ENCRYPTION_INLINE_CRYPT=y`、`CONFIG_LTO_CLANG_FULL=y`、`CONFIG_CFI_CLANG=y`、`CONFIG_MODVERSIONS=y`。
   - 成功生成 ARM64 `vmlinux`（474,555,312 bytes，with debug_info，BuildID `1ce55c77…`）、`Image`（47,860,224 bytes）、`Image.gz`、`Image.lz4`、`System.map`、`Module.symvers`；`vmlinux` 版本串含 **`5.15.180-android13-8-o-gf73647f94c84`**。
   - `out/dist` 实测 **439 个 `.ko`、5 个 `.dtb`、16 个 `.dtbo`、12 个 `.img` 文件**，另有 `abi.xml`、`abi_symbollist`、`kernel-uapi-headers.tar.gz` 等。
   - xigua 相关产物：`out/dist/xigua-22851-kalama-overlay.dtbo`、`out/dist/xigua-22851-kalama-overlay-EVB.dtbo`；目标专用合并镜像 `device/qcom/kalama-kernel/dtbs/xigua-22851-dtbo.img`（1,626,314 bytes，SHA-256 `2c4034b8779937ab9718e5d8458e111cdc0f535a17f30516c4b26b257dc839ab`）。
   - 其他镜像：`boot.img` 47,865,856 bytes、`dtb.img` 2,057,321 bytes、`dtbo.img`（通用合并）2,161,232 bytes、`vendor_boot.img` 4,935,680 bytes、`init_boot.img` 2,048 bytes、`vendor_dlkm.img` 44,261,376 bytes、`system_dlkm.img` 352,256 bytes、`super.img` 44,732,604 bytes。`super.img` 仅打包 `vendor_dlkm` 与 `system_dlkm`，不是完整 Android ROM。
6. 一手证据已提交到本仓库： [Task 02 报告](reports/task-02-kernel-baseline-build.md)、[基线 .config](reports/task-02-baseline.config)、[产物 SHA-256](reports/task-02-artifacts.sha256)、[产物摘要](reports/task-02-artifact-summary.txt)、[压缩构建日志](reports/task-02-build.log.gz)、[构建包装脚本](scripts/task-02-build-official.sh)。原始未压缩构建日志、完整 `out/` 产物保留在 WSL `/home/builder/ace2pro-build`。

### 问题与处理

- 初次 WSL NAT 模式无法访问宿主 localhost 代理，GitHub 报 TLS 错误；配置 `.wslconfig` mirrored 网络后恢复，`repo sync` 与构建网络步骤均成功。
- 官方脚本 `source vendor/oplus/kernel/prebuilt/vendorsetup.sh` 报文件不存在（固定公开 modules 分支无此文件），非致命并继续；是否因此缺少厂商预编译设置/模块仍未确认。
- `mktemp` 因 `out/target/product/kalama` 尚未创建告警、PGO 环境为空的整数表达式告警、若干 `ld.lld` 栈帧超限告警、多个非目标 DTB overlay 合并警告、重复复制 `horae_shell_temp.ko` 告警；均未阻止退出 0，未在本阶段修改源码。
- 官方 `prepare_vendor.sh` 清理阶段在临时树删除了两个跟踪的 `drivers/staging/greybus/tools/Android.mk`；构建后已用 `git checkout --` 从固定提交恢复，三个 OnePlus 仓库已跟踪文件状态为空、HEAD 未变。未对官方远程仓库或已有源码做人工修改。

### 验证边界（必须保留）

- **已做：** 源码阅读、配置生成、全量对象编译、完整 vmlinux/Image/模块链接、官方打包；生成可用作 Task 03 基线的产物并记录哈希；一次从新同步源码到打包的完整构建。
- **未做：** 第二次从零重建/位级可复现性验证；真机连接、解锁、GPT/userdata 操作、刷入；镜像签名/AVB/真机启动；dm-thin 或任何 Task 01 补丁的编译/运行；stock 对照模块/启动链完整性审计。

### 下一步

Task 03 及之后**未开始**。下一阶段若获准，应基于 [基线 .config](reports/task-02-baseline.config) 和本次产物，在独立输出中做最小差分实验，并先确认缺失的 `vendorsetup.sh` 来源及 stock 对照；详见 [Task 02 报告第 8～9 节](reports/task-02-kernel-baseline-build.md) 与 [STATUS.md](STATUS.md)。本记录不构成对真机写入或 Task 03 的授权。

## 2026-12-24 — Task 03 离线最小 dm-thin 增量、P2/P16-0002 编译与主机 lab

**状态：** Task 03 离线部分完成。未连接或操作真机，未修改 GPT/userdata，未刷入镜像。**下一步进入真机只读审计，需要用户明确连接设备。**

### 已完成

1. **独立工作区**：保留 `/home/builder/ace2pro-build`（Task02 基线，`Image` SHA-256 仍 `1647eea2…`）不动；从固定源码复制到 `/home/builder/ace2pro-task03`。三个 OnePlus 源码 `HEAD` 未变；构建后有意改动只涉及两份 `gki_defconfig`、两份 `dm-thin.c`、两份 `dm-transaction-manager.c`。
2. **Task03A（仅启用 dm-thin）**：在 `common`、`msm-kernel` 的 `arch/arm64/configs/gki_defconfig` 各加入 `CONFIG_DM_THIN_PROVISIONING=y`。最终配置确认 `DM_THIN_PROVISIONING=y`、`DM_PERSISTENT_DATA=y`、`DM_BIO_PRISON=y`、`DM_BUFIO=y`、`LTO_CLANG_THIN=y`；`System.map` 确认 `dm_thin_insert_block` 等内建符号；官方入口退出 0。`Image` SHA-256 `5f701b16…`。
3. **Task03B（P2-0001）**：在 common 与 msm-kernel 的 `dm-thin.c` 给 `thin-pool`、`thin` target 加 `DM_TARGET_PASSES_CRYPTO`，target `.version` 1.22.0→1.24.0。13:37:38–13:53:27 增量构建退出 0（15:48.52，最大 RSS 6,809,960 KiB）；`Image` SHA-256 `95b9aaa8…`。仅验证可编译/链接，**未验证 FBE/inline crypto 运行时**。
4. **Task03C（P16-0002）**：参考补丁仅适配一处上下文 `unsigned bucket`；应用到两份树的 `dm-thin.c`、`dm-transaction-manager.c`。13:56:15–14:11:10 增量构建退出 0（14:55.45，最大 RSS 6,809,904 KiB）；`dm-thin.o`、`dm-transaction-manager.o` 编译并链接成功；`Image` SHA-256 `ac264a62…`、`vmlinux` SHA-256 `be368741…`。**未做 metadata 耗尽/故障注入**。
5. **LTO 与中断**：首次 Task03A 误传第三参数 `thin`，脚本只转发 `$1,$2`，实际仍 Full LTO，在约 5.5 分钟主动中止；随后 `export LTO=thin`。Thin LTO 首次运行在 13:06:30 因执行中断停止于设备模块阶段，恢复后退出 0。A 续跑计时 11:18.50（复用部分对象，不是从零计时）；B/C 为 Thin LTO 增量计时。所有 Task03 产物都是 `-dirty` 版本串，不能直接与 Task02 Full LTO 对比大小/性能。
6. **主机侧 dm-thin + F2FS lab**：在 WSL 主机内核 6.18.33.2（非目标 5.15.180 Image）上，加载主机 `dm_thin_pool`/`f2fs`，用 64 MiB metadata + 512 MiB data 普通文件/loop 建立 pool 与两 thin 卷。两卷各自 F2FS 格式化、挂载、写入独立 marker/128 MiB 随机文件；卸载重挂、`thin_check`、冷重建后校验值一致。pool 从 0/512 用至 284/512；两卷各报可用约 280.9 MB，而池仅余约 228 MiB。**未覆盖目标内核或 inline crypto/FBE**（WSL 内核无 FS_ENCRYPTION_INLINE_CRYPT）。
7. **证据**： [Task 03 报告](reports/task-03-minimal-dmthin-bringup.md)、[补丁/哈希/日志目录](reports/task-03-evidence/)、[主机 lab 脚本](scripts/task-03-host-dmthin-lab.sh)、[主机 lab 日志](reports/task-03-evidence/task-03-host-dmthin-lab.log)。产物快照（不在仓库）在 `/home/builder/ace2pro-task03-artifacts/03a|03b|03c`。

### 问题与处理

- 官方 `prepare_vendor.sh` 每次打包仍会临时删除两棵树各一份 `drivers/staging/greybus/tools/Android.mk`；每次构建后恢复，最终仅保留有意代码/配置改动。
- `vendor/oplus/kernel/prebuilt/vendorsetup.sh` 仍缺失、`mktemp` 等 Task02 非致命告警仍在；B/C 日志无 error-like 行，均退出 0。
- 未启动目标 Image、未做 Full LTO 重编、未做第二次干净重建。

### 下一步（需要真机，先只读）

下一步需要用户连接真机并明确同意，执行只读审计：当前固件/槽位/Bootloader 官方解锁资格、真实 GPT 布局（不写入）、stock 启动镜像/模块清单/哈希与恢复路径。在此之前不刷写任何 Task03 镜像，也不将编译或主机 lab 结果表述为真机可启动。
