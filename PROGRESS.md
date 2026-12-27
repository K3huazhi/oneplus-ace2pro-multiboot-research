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

## 2026-12-24 晚 — Task 04 真机只读审计

**状态：** 用户已连接真机，只读审计完成。**暂停真机写入：不以 Task02/03 产物刷入当前设备。** 未解锁、未刷机、未清数据、未重启到 fastboot、未向设备写入任何文件。

### 真机发现

- **系统比固定基线新**：实际为 **Android 17 / SDK 37 / `PJA110_17.0.2.301(CN01)`**，安全补丁 2026-12-01，构建日期 2026-11-26，fingerprint `OnePlus/PJA110/OP5943L1:17/CP2A.260605.016/B.3e2f3d0-1859d0c-1859d08:user/release-keys`。硬件 `qcom`，`androidboot.prjname=22851`，当前槽位 **`_a`**。
- **实际内核**：`5.15.180-android13-8-o-01179-g408877dae2c9`，`#1 SMP PREEMPT Tue Jun 9 13:04:38 UTC 2026 aarch64`，clang/LLD 14.0.7；不是 Task02/03 的 `f73647f94c84`。该 commit 不在本地固定 common git 对象中；2026-12-24 查询 OnePlusOSS 三个 sm8550 仓库公开分支，最新均为 `oneplus/sm8550_b_16.0.0_*`（Ace2Pro common f736），未见 Android17 分支；GitHub API 短 SHA commit 查询返回 422。
- **root 状态**：ADB 已授权；`adb shell id` 为 `uid=0(root)`，SELinux Enforcing，上下文 `u:r:ksu:s0`，`/data/adb/ksu` 存在。设备已有 KernelSU root；本次仅只读使用，没有安装/改动 root。root 环境有完整性伪装类模块（未在公开证据枚举个人模块）。
- **Bootloader 实际已解锁**：`getprop` 为 `verifiedbootstate=green`、`flash.locked=1`，但 `/proc/bootconfig` 为 **`androidboot.verifiedbootstate="orange"`**；getprop 值被 root/伪装环境改写，不能当作未解锁证据。未重启进 fastboot；据 bootconfig 判为 orange/已解锁。`ro.oem_unlock_supported=1`。
- **实际内核配置**：root 可读 `/proc/config.gz`；`# CONFIG_DM_THIN_PROVISIONING is not set`、`DM_DEFAULT_KEY=y`、`DM_CRYPT=y`、`F2FS_FS=y`、`FS_ENCRYPTION_INLINE_CRYPT=y`、`BLK_INLINE_ENCRYPTION=y`、`CFI_CLANG=y`、`MODVERSIONS=y`、`LTO_CLANG_FULL=y` / Thin 未设置。与 Task02 GKI-only 配置（同 6996 行）只有 3 项实质差异：`ARCH_SUPPORTS_PGO_CLANG`（设备 y vs Task02 n）、`OPLUS_FEATURE_SCHED_DDL`（设备 y vs Task02 n）、`UNUSED_KSYMS_WHITELIST` 构建根路径不同。Task03 产物为 Thin LTO，实际 Full LTO；配置近似不等于同源码/同构建。
- **真实 GPT（`/dev/block/sda`）**：4096-byte LBA，总字节 507,137,490,944；LBA first usable 6 / last usable 123,812,858；primary/backup header 与 entries CRC 均通过且 entries 完全一致。14 分区连续无缝铺满：ssd、persist、misc、keystore、frp、super、vbmeta_system_a/b、vbmeta_vendor_a/b、metadata、rawdump、splash_odm、userdata。`super` LBA 8712–3,940,871（15 GiB）；`metadata` LBA 3,940,936–3,957,319（64 MiB，sda11）；`userdata` LBA 4,031,212–123,812,858（490,625,626,112 B≈456.93 GiB，sda14）。**super 与 userdata 之间夹 7 个分区**，磁盘尾部 userdata 延伸到 last usable，无空闲空间。
- **参考布局工具直接被拒**：`storage/thin_a_layout.py::propose()` 第 269–270 行要求 `se+1==us and ue==last`；本机 `se+1=3,940,872 != us=4,031,212`，抛 `only contiguous super then final userdata replacement is supported`。返回的布局也声明 `deployable=False, requires_data_recreation=True`。GPT 有 18 个全零空 entry，空 entry 够用不是瓶颈；瓶颈是空间/分区语义。
- **加密与空间**：`/data` 挂载 `/dev/block/dm-17` F2FS（inlinecrypt），dm-17 slave 为 sda14；`df -k`: 479,124,540 KiB 总、234,494,232 已用、244,630,308 可用（约 224 GiB 已用）。`/metadata` 为独立 F2FS sda11，63,472 KiB 总、50,412 已用、13,060 可用（80%）。fstab userdata 使用 `fileencryption=aes-256-xts:aes-256-cts:v2+inlinecrypt_optimized+wrappedkey_v0`，metadata_encryption `aes-256-xts:wrappedkey_v0`，keydirectory `/metadata/vold/metadata_encryption`。metadata/rawdump/splash_odm 不可当空闲区。
- **active slot 启动链**：boot_a→sde13（192 MiB 容量，header v4，kernel_size 54,123,008，SHA-256 8fae1260…）、init_boot_a→sde32（8 MiB，ramdisk_size 2,863,730，SHA-256 00cc071b…）、vendor_boot_a→sde24（SHA-256 f72d30c9…）、dtbo_a→sde17（SHA-256 2b61be62…）、recovery_a→sde28、vbmeta_a→sde16、vbmeta_system_a→sda7、vbmeta_vendor_a→sda9。Task03C Image 为 42,269,184 B；Task02/03 `init_boot.img` 仅 2,048 B，与真机 init_boot_a 约 2.86 MB ramdisk 明显不同。

### 结论与下一步

- **暂停写入**：不刷 Task02/03 的 boot/init_boot/vendor_boot/DTBO/vbmeta/super/vendor_dlkm；这不是已证实的硬件不兼容结论，而是源码/启动链/布局不匹配且无恢复演练，风险不可接受。
- 首选：等待/取得与 `PJA110_17.0.2.301`、内核 `g408877dae2c9` 匹配的 OnePlus 公开源码，按默认 Full LTO 重编并对照 KMI/模块/DTB；同时离线基于真实 GPT 重新设计 thin 布局（例如 userdata 尾部缩容方案），不依赖原 `se+1==us` 工具。若降级 Android16，需完整备份、可恢复固件与用户明确授权。DSU/GSI/多用户等非侵入替代也应作为独立性价比选项评估。
- 证据：[Task 04 审计报告](reports/task-04-device-readonly-audit.md)、[脱敏证据目录](reports/task-04-evidence/)。原始 GPT/启动镜像只读 dump 仅保存在本机 Windows 临时目录，未提交。

## 2026-12-24 23:06 — Task 05 进展快照（进行中）

- **目标**：排查与真机 Android17/`g408877dae2c9` 匹配的公开内核源码，并研究真实 GPT 下的布局改造。仍只离线分析/本机实验，不写手机。
- **源码排查**：GitHub API 复查 OnePlusOSS 三个 sm8550 repo 公开分支（common 12、device 19、modules 19），最新均为 `b_16.0.0_*`；仍无 `b_17`/Android17 分支；`kernel_manifest` `oneplus/sm8550` 仍 `9429a781afe6`。本地固定树无 `408877dae2c9`。
- **参考布局**：精确复读 `storage/thin_a_layout.py::propose()`：要求 `se+1==us and ue==last`，返回 `deployable=False`、`requires_data_recreation=True`；参考 README/PORTING 明确“不能直接刷机”、无损迁移/完整安装流程未覆盖、OnePlus 为待贡献目录。
- **F2FS 缩容**：目标 f736 `fs/f2fs/gc.c:2070 f2fs_resize_fs()` 有 shrink 代码路径；真机 `/system/bin/resize.f2fs` 是 fsck.f2fs symlink，版本 `resize.f2fs 1.16.0 (2023-04-11)`。WSL 自带 1.14 manpage 仍写只支持扩展；已 clone f2fs-tools v1.16.0（commit `06c027abc6153c4a97cba5317844e8dcaaee3cf7`）并装好构建依赖，准备在**普通文件镜像**做离线 shrink 实验（尚未完成）。
- **布局方向（仅分析）**：A 破坏性重建——若 super 不扩张，可考虑从旧 userdata 起点 `us=4,031,212` 直接分配 pool/roles，无需紧邻 super，但原 userdata/224 GiB 数据将不保留；B 保留数据尾部缩容——缩小 userdata 尾部后新增分区，现有 Android 的 `/data` 不在 thin 池中，不能实现原参考的共享空闲空间，需另行设计。
- **工作记录**：[reports/task-05-source-and-layout.md](reports/task-05-source-and-layout.md)。未提交任何设备镜像或原始 GPT。

## 2026-12-24 23:12 — Task 05 离线研究完成

- **源码可获取性**：按 GitHub REST API 时间戳 23:11:49 +08:00 复查，OnePlusOSS 三个 sm8550 公开仓库共 12/19/19 个分支，最新仍全部是 `b_16.0.0_*`，无 Android17/`b_17`；manifest sm8550 仍 `9429a781afe6`。没有找到匹配 `g408877dae2c9` 的公开来源。证据 `reports/task-05-evidence/source-availability.txt`。
- **F2FS 1.16 主机离线缩容实验（不接触手机）**：自建 f2fs-tools v1.16.0（tag commit `06c027abc6153c4a97cba5317844e8dcaaee3cf7`），在 WSL 6.18 主机普通文件+loop、F2FS 1 GiB + 400 MiB random payload 上，分别缩到 768 MiB（缩25%）、704 MiB（缩31.25%）、512 MiB（缩50%，紧，约92% used）：三轮 `resize_exit=0`、`fsck_exit=0`、truncate/重挂后 marker+payload SHA-256 一致。fsck 均有 `Invalid CP CRC offset: 0` / `fixing SIT types` 告警，非零告警清零；未验证真实 `/data`、FBE/inlinecrypt、掉电/高碎片。脚本：`scripts/task-05-f2fs-shrink-lab.sh`，日志与 provenance 在 `reports/task-05-evidence/f2fs-*`。
- **真实 GPT 容量算术**：新增只读脚本 `scripts/task-05-layout-calc.py`（不生成 GPT、不写机），输出 `reports/task-05-evidence/layout-scenarios.txt`。
  - 方向 A 破坏性重建：super 不扩张时从旧 userdata 起点 `us=4,031,212` 排 roles；440 GiB pool +1 GiB thin_meta +64 MiB metadata2 +1 GiB reserve（external backup=0）共442.0625 GiB，在456.9307 GiB旧 userdata内可放，余14.8682 GiB；加8 GiB示例 backup 后余6.8682 GiB。需清空约224 GiB现有数据/当前 Android17；super 15 GiB是否足够双系统未知；8 GiB示例不是全量备份。
  - 方向 B 保留现有数据尾部缩容：保留300/320/384/400/440 GiB userdata 时，扣除1 GiB thin_meta+64 MiB metadata2+1 GiB reserve后最大 pool 分别154.8672/134.8672/70.8672/54.8672/14.8672 GiB（无本地backup；保留320 GiB时已用约69.88%）。保留当前 stock `/data` 时它不在 thin 池中，非参考共享空闲空间模型，需改架构/安装器；不能保留现有数据又照搬440 GiB pool。
- **结论**：Task05离线部分完成，但无可部署方案；继续暂停真机写入。证据校验将在 `reports/task-05-evidence/SHA256SUMS`。下一步需用户选择等待官方源码、备份后研究破坏性实验路线、或转向不改内核的替代；任何写机另行明确授权。

## 2026-12-25 00:21 — Task 06 选项评估：回滚官方 ColorOS16

- 用户说明当前 `PJA110_17.0.2.301(CN01)`/ColorOS17 是**第三方移植版**，OnePlus 官方未给 PJA110 发布官方 Android17；因此当前 `g408877dae2c9` 是移植系统带来的内核，不能代表官方 PJA110 Android17 基线。
- GitHub API 复查最新提交消息：`android_kernel_common_oneplus_sm8550` branch `oneplus/sm8550_b_16.0.0_ace_2_pro` 的 `f73647f94c84` 提交消息为 **`Synchronize code for OnePlus PJA110_16.0.3.500(CN01)`**（2026-03-11）；modules `de57127e1001` 同消息；device `30483bd53804` 最近消息为 16.0.2.400。Task02 固定的三棵源码树正好对应这些提交。
- **结论：回滚官方 ColorOS16 路线可行，且比等待官方 Android17 源码现实；但目标应是官方完整固件 `PJA110_16.0.3.500(CN01)`（CN01），不能任意 ColorOS16 包。** 会清空现有约224 GiB数据、覆盖移植系统/root，需先完整备份、取得官方完整包/救砖方式；保持 Bootloader 解锁，不要重锁。
- 回滚后只读验证：`ro.build.display.id`/fingerprint 对应官方 16.0.3.500；`/proc/version` 包含 `gf73647f94c84`；`/proc/config.gz`、GPT/metadata 重新审计。若内核串不符则停止，不刷Task03。后续再按默认 Full LTO 重建。
- 评估文档 `reports/task-06-rollback-option.md`。**尚未开始回滚；本轮未刷写或修改手机。** 还需用户确认是否接受清空数据，以及是否有官方完整包/回滚方法。

## 2026-12-25 13:15 — Task 07 官方 ColorOS16 回滚后只读复核

- 用户已降级；只读确认：`PJA110_16.0.3.500(CN01)`，Android16/SDK36，OTA `PJA110_11.H.11_3110_202601292238`，增量 `T.d23ed3_153c750_152d292`（构建2026-01-29，安全补丁2026-02-01），官方 PJA110 fingerprint。Bootloader `orange` + `flash.locked=0`（属性一致，不再有移植版伪装）；`ro.boot.slot_suffix=_a`。
- 当前 ADB `uid=2000(shell)`、`which su` 空、`/data/adb` permission denied → **无 root 可用**；本次未运行 adb root/提权，未写设备。`/data` 已被回滚清空到近新状态：总计479,124,540 KiB、已用7,901,324 KiB（2%）、可用471,092,144 KiB；dm-69 f2fs inlinecrypt。`/proc/config.gz` shell 可读（world-readable），已带走分析。
- 官方内核：`5.15.180-android13-8-o-01176-g6333b0dbc8ed`，构建于2025-12-12，clang14.0.7。**与公开 f736 提交hash不同**；但 OnePlusOSS common f736 与 modules de571 的提交消息都是 `Synchronize code for OnePlus PJA110_16.0.3.500(CN01)`；公开 OSS 同步 commit 与厂商内部 build hash 不要求相同。**修正 Task06 验收标准：不能只看 `/proc/version` 是否含 gf736。**
- 官方 `/proc/config.gz` 6996行，与 Task02 GKI config 6996行仅2项差异：`ARCH_SUPPORTS_PGO_CLANG` 官方 y/Task02 n；`UNUSED_KSYMS_WHITELIST` 路径。移植版多出的 `OPLUS_FEATURE_SCHED_DDL=y` 差异消失。官方 `DM_THIN_PROVISIONING` 仍未启用，DM_DEFAULT_KEY/DM_CRYPT/F2FS/inline crypt/BLK_INLINE/Full LTO/CFI/MODVERSIONS 已启用。
- 因无 root，无法重读 `/proc/bootconfig`、raw GPT、启动链sha、`/metadata`；只确认 `super→sda6`、`userdata→sda14`、`metadata→sda11`、`/data`总量同Task04。**旧Task04 GPT/哈希不能当成回滚后证明**；后续需用户授权 re-root 或 TWRP/fastboot 只读环境重审。
- 结论：源码阻塞大幅缓解，回滚到官方16.0.3.500方向正确；仍不能直接刷 Task03 Thin LTO，下一步离线 Full LTO 重建 + KMI/模块/启动产物对照。`/data` 现在几乎为空，若后续选破坏性重建实验，数据损失的障碍已大幅下降，但备份/恢复/安装器仍未完成。报告 `reports/task-07-post-rollback-audit.md`、证据 `reports/task-07-evidence/`；更新 README/STATUS/PROGRESS 并推送。本轮只读，无设备写入。

## 2026-12-25 13:25 / 2026-12-26 00:43 — Task 08 root 级复核与 Full LTO + PGO 重建

- 用户开放 root ADB。root 只读复核：`id` uid=0 context `u:r:ksu:s0`，SELinux Enforcing，`/data/adb/ksu` 存在；`/proc/bootconfig` verifiedbootstate=orange、slot `_a`、prjname 22851；getprop orange/flash.locked=0 一致。
- **GPT 与 Task04 同几何**：重读 sda primary/backup，header/entries CRC 均通过、两表 entries 一致；14 分区名称/LBA/大小程序比对 `rows==oldrows` 为 True。super/userdata 仍不相邻且无空闲。`/data` dm-69 f2fs inlinecrypt，used约7.98M/479.12M KiB（2%），avail约471.15M KiB；`/metadata` sda11 总63,488 KiB/used35,852（57%）/avail27,636；FBE wrapped-key 配置同前。`/data`用户数据已因回滚清空。
- active slot `_a` 新哈希（与Task04全不同）：boot_a `2040c282…`、init_boot_a `c8b0ecf2…`、vendor_boot_a `7a0a289c…`、dtbo_a `3757b870…`、vbmeta_a `d230a1c7…`、vbmeta_system_a `7fde18f8…`、vbmeta_vendor_a `ec878bd3…`；完整值在 `reports/task-08-evidence/root-postrollback-audit.txt`。
- **Task08 构建：Full LTO + 官方 PGO profile**，在 `/home/builder/ace2pro-task03` 用 `LTO=full KERNEL_PGO_FLAG=2 GKI_KERNEL_PGO_FLAG=2` 构建 Task03C（dmthin+P2+P16-0002）组合，`taskset -c 0-11 ./kernel_platform/oplus/build/oplus_build_kernel.sh kalama gki`：开始2026-12-25 13:27:28，结束2026-12-26 00:43:27，**退出码0**。`/usr/bin/time` wall 11:15:45（包含按用户要求 SIGSTOP 暂停约9h37，不是无停顿基准），最大 RSS 11,339,432 KiB。日志确认 `LTO full`、`kpgo use profile`、`KCFLAGS_PGO=-fprofile-use=.../pgo-profiles/vmlinux_v1.profdata`、`ARCH_SUPPORTS_PGO_CLANG=y`、`LTO_CLANG_FULL=y`、`DM_THIN_PROVISIONING=y`。生成439 .ko、5 .dtb、16 .dtbo、12 .img。
- Task08 产物哈希：Image 54,323,712 B `9ba13c8b…`；vmlinux 553,334,088 B `9d221590…`；System.map `1fb9f1de…`；Module.symvers `2c58cf40…`；boot.img 54,329,344 B `97e6c874…`；vendor_boot 4,935,680 B `bd9b8199…`；init_boot **2,048 B** `176bb0ee…`；vendor_dlkm 44,265,472 B `3f9607b6…`；system_dlkm 352,256 B `c51fea99…`；super 44,736,700 B `ab4e8c80…`。完整哈希在 `reports/task-08-evidence/task08-SHA256SUMS.txt`、日志 gzip/配置 gzip 同目录；WSL快照 `/home/builder/ace2pro-task03-artifacts/full-lto-pgo/`。对比Task03C Thin LTO：Image 42,269,184 B `ac264a62…`、vmlinux 517,052,592 B `be368741…`、Module.symvers `f5f03985…`、gki-info哈希相同但产物明显不同，不可混用。
- **未验证**：Task08镜像从未启动/真机加载；KMI/模块/签名/AVB/FBE/inline crypto/init_boot/vendor_boot打包差异未解决；未授权刷机。下一步 Task09 离线 KMI/ABI/启动链对照；GPT/布局仍为方向A/B研究。报告 `reports/task-08-root-audit-and-full-lto-pgo.md`、证据 `reports/task-08-evidence/`；README/STATUS/PROGRESS 更新并推送。全程未向手机写入。

## 2026-12-26 — Task 09 KMI/ABI 与启动链打包对照

- **Module.symvers 对照**：Task02 基线与 Task08 Full LTO+PGO 的 `Module.symvers` **逐字节相同**（715,442 bytes / 10,834 行，SHA256 `2c58cf40…`）；Task03C Thin LTO 的 SHA 为 `f5f03985…`，但只是 46 行顺序不同，按行排序规范哈希相同、symbol→CRC/module/export 差异数为0；三份 `gki-info.txt` 同为 `6f28adc6…`。结论：dm-thin/P2/P16/PGO 未改变导出符号/CRC KMI（仅此层面）。
- **模块清单/打包阻断**：官方 root 只读 `/vendor_dlkm/lib/modules`: 392项/386 `.ko`；Task08 `out/dist`:439 `.ko`；交集292，官方独有94（`camera.ko`、`msm_drm.ko`、`msm_kgsl.ko`、`msm_video.ko`、`audio_*`、`qca_cld3_*`、`wlan_firmware_service.ko`、`rmnet_*`、`q6_dlkm.ko`等），Task08独有147（`arm_smmu.ko`、`ufs_qcom.ko`、`clk-qcom.ko`、`pinctrl-kalama.ko`等）。原因线索：构建首部 `vendor/oplus/kernel/prebuilt/vendorsetup.sh: No such file or directory`，导致 EXT_MODULES 未包含大量 `vendor/qcom/opensource` 模块；且公开 device 分支最新30483仍是16.0.2.400，官方模块 vermagic 却是 `5.15.180-gdc4a4a133fda`（Task08模块为 `5.15.180-g30483bd53804-dirty`）；官方与Task08同名模块体积差异大（bam_dma 65,944B vs 541,792B；oplus_locking_strategy 143,536B vs 1,926,816B）。
- **init_boot.img 空头根因**：Task08 `init_boot.img` 2048B，v0头 `header_version=0`、`kernel_size=0`、`ramdisk_size=0`、page_size2048；`build_utils.sh` 仅在 `GKI_RAMDISK_PREBUILT_BINARY` 文件存在时给 `MKINITBOOTIMG_ARGS` 加 `--ramdisk` 与 `--header_version`，本次仅 `--output`，mkbootimg 静默生成最小空头且日志仍打印 created、构建退出0。Task08 `boot.img` v4 kernel_size=54,323,712与Image一致；`vendor_boot.img` magic VNDRBOOT；但缺有效init_boot→启动链不成立，**Task08不可刷**。
- **下一步 Task10（离线）**：修复厂商构建输入（vendorsetup.sh/EXT_MODULES/预置ramdisk）并取得匹配的device源码/模块，重构建后核对官方386模块全覆盖与vermagic/签名/AVB/init_boot v4；仍需用户明确刷机授权。报告 `reports/task-09-kmi-and-boot-chain-audit.md`、证据 `reports/task-09-evidence/`。未写入手机。

## 2026-12-26/27 — Task 10 Test1 启动失败排错与 boot 重打包（用户已恢复手机，不再操作）

- **事故**：用 Task08 `boot.img` 执行 `fastboot boot boot-test1.img`（非 flash）：发送53,056 KB OKAY，随后 `Booting FAILED (Status read failed (Too many links))`；设备变成 Qualcomm HS-USB Diagnostics 900E(COM16)，再次进 fastboot 时 current-slot 为 b（原 a）。`fastboot --set-active=a` + reboot 仍诊断；再次 fastboot 后 `set-active=a` 并 `fastboot flash boot_a`（官方 boot.img）/`flash init_boot_a`（kernelsu_patched_20251231_160832.img）成功、current-slot a、reboot 后仍诊断。最终用户用官方完整包自行恢复。**已确认 flash 仅写 boot_a、init_boot_a；未 flash 其他分区；未保存 raw 备份是流程错误。**
- **根因证据**：原 Test1 boot size54,329,344 B，header v4 kernel_size54,323,712、ramdisk0、**os_version=0**、无AVB footer；官方 stock boot size201,326,592 B，kernel_size54,123,008、os_version**0x1a0001a2**，AVB footer offset201,326,528 SHA256_RSA4096 OEM key sha1 `30e0d4…`，original image size54,128,640。官方 vbmeta chain boot期望OEM key；VAB仅A有效（用户说明），fastboot boot 失败导致 b/a状态问题，离线不能进一步定因。
- **修复打包**：官方 `oplus_build_repack_bootimg.sh` 可以从stock解包参数（`--os_version 13.0.0 --os_patch_level 2026-02`）并加testkey AVB；但其 `--cmdline ''` 被shell当字面产生 `0x27 0x27`。最终采用对原Task08 boot仅补 os_version=0x1a0001a2，再以 OPlus 仓库 testkey_rsa2048（SHA256_RSA2048，公钥sha1 `cdbb77…`）和 partition_size=201326592 添加hash footer。成品 `OpenWsa\test1\boot-test1.1.img`：201,326,592 B，SHA256 `023c024f6fca3a8f89abef78e49851ddbbea9ca67c22f3cb15da013e4cfee47f`；header与stock仅kernel_size offset9/10不同；cmdline空。**未真机验证，不能称可启动；非OEM testkey只可能在已解锁orange下被接受。**
- 用户要求“手机你别管了，我恢复了，你排错下一步”；本轮起不再操作手机。报告 `reports/task-10-test1-boot-postmortem.md`、证据 `reports/task-10-evidence/`；README/STATUS/PROGRESS 更新并推送。

## 2026-12-27 — Task 11 官方 vendor 模块导入 CRC 对照（纯离线）

- 从官方 `C16.0.3.500\images\vendor_dlkm.img`（171,933,696 B，ext4）用 debugfs 离线提取全部 **386 个 stock `.ko`** 到 WSL `/home/builder/stock-vendor-dlkm-extract`；未访问手机。
- 新脚本 `scripts/task-11-kmi-compare2.py` 解析 ELF64 `__versions` 的 23,993 条导入记录、`.symtab` 中的 `__ksymtab_*` 导出和 `.modinfo`。对照 Task08 Full LTO+PGO `Module.symvers`（10,834 导出）：
  - **22,997 条**内核导出符号导入 CRC 全匹配，**0 个 mismatch**；
  - **996 条（568 个唯一符号）**由 stock vendor 模块自身互相导出（如 `gpr_*`、`wlfw_*`、`mmrm_*`），不是内核 KMI 缺口，且 0 条既不在 Task08 symvers 也不在 stock vendor 导出中；
  - 同名 292 个模块中 282 个 `__versions` 节字节完全相同；8 个 OPlus 模块（oplus_chg_v2/data_module/game_first/network_linkpower/networks_tuning/qr_scan/score/vnet）导入集合因构建配置有差异但共有符号 CRC mismatch=0；`.modinfo` 除 vermagic/scmversion/intree 外仅 3 处差异（srcversion 与 depends：oplus_chg、oplus_network_linkpower_module 缺 qmi_helpers、oplus_networks_tuning 缺 oplus_data_module）。
- **结论**：只要保留官方 stock `vendor_dlkm`，仅替换 boot 内核的 Test1.1 路线在导入符号 CRC/KMI 层面与官方386模块兼容（22,997/22,997）。这并不证明启动/FBE/实际加载成功；Task09 的完整自建 vendor_dlkm 仍受94模块缺失/device源码/vermagic问题阻塞。最小 Test1.1 测试组合应为 `boot-test1.1.img` + stock vendor_dlkm、system_dlkm、init_boot、vendor_boot、dtbo、vbmeta（不刷 Task08 自建 vendor_dlkm/init_boot）；仍需用户重新授权与官方完整恢复前提，当前不操作手机。
- 证据 `reports/task-11-evidence/task-11-official-module-kmi.txt`、`kmi-summary.txt`；报告 `reports/task-11-official-module-kmi-check.md`；更新 README/STATUS/PROGRESS 并推送。全程离线。
