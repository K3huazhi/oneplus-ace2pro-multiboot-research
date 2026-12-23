# Task 02：OnePlus Ace 2 Pro 目标内核基线构建可行性验证

> 设备：OnePlus Ace 2 Pro（PJA110 / `xigua`）  
> 审计日期：2026-12-23（Asia/Shanghai）  
> 性质：**未修改内核源码的基线构建**。只使用固定源码和官方构建入口；未移植任何多系统补丁，未连接/操作真机，未修改 GPT 或 userdata，未刷入任何镜像。  
> 结论：**在独立 Linux（WSL2 Ubuntu 22.04）环境中，固定源码的完整基线构建已成功完成（退出码 0）**。这证明构建链可用，**不等于**这些镜像能在真机启动。

## 1. 结论摘要

| 检查项 | 结果 |
| --- | --- |
| 官方构建入口是否可用 | 是。使用固定的 `OnePlusOSS/kernel_manifest` 清单组合源码和预编译工具链后，官方 `oplus_build_kernel.sh kalama gki` 可执行并退出 0。 |
| Windows 原生构建是否可行 | **不适合作为本次实际构建环境**。主机没有 make/clang/gcc/ld.lld/bazel/java；脚本依赖 bash、Linux 符号链接和 Linux x86_64 预编译工具链。实际改用 WSL2 Ubuntu 22.04。 |
| 配置生成 | **已完成**。GKI 的 `.config` 与最终设备内核 `.config` 均已生成并核对。 |
| 对象编译 | **已完成**。完整构建日志可见大量 `CC`/`LD [M]`/`.mod.o` 输出，无致命错误。 |
| 完整链接 | **已完成**。成功生成 `vmlinux`（含 debug_info 的 ARM64 ELF）和 `Image`；`vmlinux` 的版本串含 `5.15.180-android13-8-o-gf73647f94c84`。 |
| 是否获得可供后续研究的构建产物 | **是**。位于 WSL 的 `/home/builder/ace2pro-build/out/dist` 及对应构建输出目录；报告附产物清单、SHA-256 和日志。 |
| 能否据此断言真机可启动 | **不能。** 没有刷机、加载模块、验证签名/AVB、校验 stock 模块完整性或运行启动测试。 |
| 是否进行了第二次干净重建/位级复现 | **没有。** 本次完成一次从新同步源码到完整打包的成功构建；固定输入与脚本已记录，但位级可重复性未验证。 |

成功构建后的关键统计：

- 官方入口退出码：**0**。
- 墙钟时间：**1:04:09**（22:20:51–23:25:00，Asia/Shanghai）。
- `/usr/bin/time` 记录的最大常驻内存：**11,030,676 KiB ≈ 10.52 GiB**；全 LTO 链接期间观察到的 swap 使用最高约 **13 GiB**。
- 最终 `out/dist` 大小：**约 1.4 GiB**；完整 `out` 与 `kernel_platform/out` 目录各约 **7.3 GiB**；WSL 根文件系统使用量由约 13 GiB 增至 28 GiB。
- `out/dist` 中：**439 个 `.ko`**、**5 个 `.dtb`**、**16 个 `.dtbo`**、**12 个 `.img`** 文件。
- 最终 `.config`（`out/dist/.config` 与 `out/msm-kernel/.config` 一致）SHA-256：`c43f104db55808cf6a9cb39b32b363ff47de69da8c1d12cbb5e483fb59778459`。
- 最终 `.config` 明确为 **`# CONFIG_DM_THIN_PROVISIONING is not set`**，与 Task 01 的静态风险判断一致；因此后续要启用 dm-thin，至少需要配置层变更和重新构建。

---

## 2. 固定源码提交及校验信息

### 2.1 用户指定的固定对象

| 对象 | 仓库 / 分支 | 固定提交 | 用途 |
| --- | --- | --- | --- |
| 目标公共内核 | [OnePlusOSS/android_kernel_common_oneplus_sm8550](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550)，`oneplus/sm8550_b_16.0.0_ace_2_pro` | `f73647f94c84f5eabcaa00500594e152a29a4d38` | `kernel_platform/common` |
| 设备配置/设备内核 | [OnePlusOSS/android_kernel_oneplus_sm8550](https://github.com/OnePlusOSS/android_kernel_oneplus_sm8550)，`oneplus/sm8550_b_16.0.0_ace_2_pro` | `30483bd5380464b2fcdec9d5002ba4e4086620a0` | `kernel_platform/msm-kernel` |

### 2.2 官方构建所需的辅助固定对象（未更换基线）

仅靠上述两个仓库不能完成官方构建。根目录 Makefile/构建脚本和 `vendor/`、`kernel_platform` 的其余部分由 OnePlus 官方构建清单提供。本次固定了：

- 官方构建清单仓库 `OnePlusOSS/kernel_manifest` 分支 `oneplus/sm8550` 的提交 **`9429a781afe67f89689269575937bb457ca158d2`**（2025-12-26，`add oneplus_ace2_pro_b.xml`）。
- 清单文件 [`oneplus_ace2_pro_b.xml`](https://github.com/OnePlusOSS/kernel_manifest/blob/9429a781afe67f89689269575937bb457ca158d2/oneplus_ace2_pro_b.xml)，对应官方 README 的构建入口。
- 第三个 OnePlus 源码仓库 [android_kernel_modules_and_devicetree_oneplus_sm8550](https://github.com/OnePlusOSS/android_kernel_modules_and_devicetree_oneplus_sm8550)，同分支，repo 同步得到的固定提交 **`de57127e10013d7269e791b43b8fce6718896e70`**（与公共内核同日同步 `PJA110_16.0.3.500(CN01)`）。
- 清单还固定了 13 个来自 CodeLinaro 的预编译工具链/构建依赖（clang、NDK、build-tools、bazel、JDK、GCC、DTC、mkbootimg 等），完整列表与提交见 [task-02-resolved-manifest.xml](task-02-resolved-manifest.xml)。

`repo sync` 成功后的 `repo manifest -r` 快照保存为 [task-02-resolved-manifest.xml](task-02-resolved-manifest.xml)。其中三个 OnePlus 仓库的 revision 正是：

```text
kernel_platform/common       f73647f94c84f5eabcaa00500594e152a29a4d38
kernel_platform/msm-kernel   30483bd5380464b2fcdec9d5002ba4e4086620a0
.                            de57127e10013d7269e791b43b8fce6718896e70
```

### 2.3 源码完整性与关键文件校验

- `repo sync` 返回 0（22:11:56–22:19:40）。
- 构建前确认三个 OnePlus 工作树的 `HEAD` 与上表一致，且已跟踪文件均无本地修改。
- 构建后验证 `HEAD` 未变。官方 `prepare_vendor.sh` 的 Android 树清理段删除了两个跟踪文件（各树的 `drivers/staging/greybus/tools/Android.mk`），已在构建完成后用 Git 从固定提交恢复，最终三个工作树的已跟踪文件状态为空（干净）。**没有对官方仓库已有源码做任何编辑或补丁**；详见第 6 节。
- 关键输入文件 SHA-256（完整工具链列表在 resolved manifest）：

| 输入 | SHA-256 |
| --- | --- |
| `logs/manifest-resolved-after-sync.xml` | `f9c2010d7d7fab44c309bb821751b28e9ab05953ab011d7aeac703d55a9852dc` |
| `.repo/manifests/oneplus_ace2_pro_b.xml` | `f8f39d615e8bcb12f76e54310965ee2218a0be985b94555d55e19adc7c4fafe3` |
| `msm-kernel/build.config.msm.kalama` | `ef64f5932366e34ab7de7b34150a2be5c674b38d08b170eb051c9210eb09b60e` |
| `msm-kernel/build.config.msm.gki` | `86c10973974fcf5ed995a9bd4a076e613c1c97cedc4caed047890f03a768d8e3` |
| `common/build.config.gki.aarch64` | `855baa94dcb2b9b1462da4bf2ca874ef7c43af52c4eb9c786ef975c45bda1279` |
| `msm-kernel/arch/arm64/configs/vendor/kalama_GKI.config` | `473b615f99df7919cadf7f41e40ee04bbca163db56c041be4ba1f2a4916bd904` |
| `common/arch/arm64/configs/gki_defconfig` | `82d73e3247e6f2f1295b6926fd016d52a9817706aed5ddee3c1cde3b917c5106` |

CodeLinaro 预编译工具链由清单固定提交；本次实际使用的 Clang 为预编译 `clang-r450784e`，版本串为 `Android (8508608, based on r450784e) clang version 14.0.7`。`common/build.config.constants` 给出 `CLANG_VERSION=r450784e`、`BRANCH=android13-5.15`。

---

## 3. 构建环境及依赖

### 3.1 主机与 Windows 原生可行性

探测到的主机：Windows 11 专业工作站版 Build 26300，Intel Xeon E5-2673 v3（12 核/24 逻辑处理器），物理内存 15.8 GB；C: 可用约 399.8 GB、E: 可用约 429.6 GB。Windows 端 PATH 中没有 `make`、`clang`、`gcc`、`ld.lld`、`bazel`、`java`；只有 Git、Python、WSL 等。

**判断：不适合直接用 Windows 原生环境完成本次官方构建。** 依据：

- 官方构建脚本为 Bash（`oplus_build_kernel.sh`、`oplus_setup.sh`、`build.sh`、`prepare_vendor.sh` 等）；
- 树中的 `kernel_platform/build/android` 等条目是 Linux 符号链接；
- 预编译工具链路径明确是 `prebuilts/clang/host/linux-x86`、`prebuilt/ndk-r23` 等 **Linux x86_64 ELF** 工具；
- Android 内核 Kbuild、DTC、mkbootimg、lz4 等打包步骤依赖 POSIX 工具及大小写敏感路径（源码中还有名为 `aux.c` 的文件，Windows 原生路径会触发保留名问题）。

因此本次使用 **WSL2 的独立 Ubuntu 22.04 LTS** 作为 Linux 构建环境。没有在 Windows 原生环境进行内核构建尝试；这是基于工具链和脚本依赖作出的可行性判断。

### 3.2 实际使用的 Linux 环境

| 项目 | 值 |
| --- | --- |
| WSL 发行版 | Ubuntu 22.04.5 LTS（`Ubuntu-Ace2Pro`，安装在 `E:\WSL\Ubuntu-22.04`） |
| WSL 内核 | `Linux 6.18.33.2-microsoft-standard-WSL2 x86_64` |
| WSL 配置 | `.wslconfig`：`networkingMode=mirrored`、`memory=12GB`、`swap=24GB`；启动后 `free -h` 显示约 11 GiB RAM、24 GiB swap |
| 工作区 | `/home/builder/ace2pro-build`（WSL ext4 根文件系统，未放在 `/mnt/c` 上） |
| 并行度 | 以 `taskset -c 0-11` 运行官方命令，使脚本中的 `nproc` 为 **12**，`MAKEFLAGS` 为 `-j12` |
| 网络 | Windows 本机代理 `127.0.0.1:7897`；通过 WSL2 mirrored 网络访问 GitHub、CodeLinaro 和 Ubuntu 软件源 |
| 首次可用磁盘 | WSL 根文件系统约 955 GB 可用；构建后根文件系统使用 28 GB |

**WSL2 建立过程（环境准备，不是源码修改）**：

```powershell
wsl --install -d Ubuntu-22.04 --no-launch --location E:\WSL\Ubuntu-22.04 --name Ubuntu-Ace2Pro
```

`.wslconfig`：

```ini
[wsl2]
networkingMode=mirrored
memory=12GB
swap=24GB
```

然后执行 `wsl --shutdown` 并重新启动。最初 WSL NAT 模式报“检测到 localhost 代理配置，但未镜像到 WSL”，从 WSL 访问 GitHub 出现 `GnuTLS recv error (-110)`；改为 mirrored 后，GitHub HTTPS、CodeLinaro 与 `git ls-remote` 均正常。Windows 本地代理仅监听 `127.0.0.1:7897`，这也说明 NAT 模式下代理不可达。

### 3.3 安装的构建依赖

在 Ubuntu 中以 root 安装（使用代理、`DEBIAN_FRONTEND=noninteractive`）：

```bash
apt-get update
apt-get install -y --no-install-recommends \
  build-essential bc bison flex libssl-dev libelf-dev libncurses-dev \
  cpio rsync zip unzip xz-utils zstd lz4 device-tree-compiler repo ca-certificates
apt-get install -y --no-install-recommends python-is-python3 dwarves libfdt-dev
```

实测版本：GNU Make 4.3、host GCC 11.4.0、Ubuntu Python 3.10.12、Git 2.34.1、Bison 3.8.2、Flex 2.6.4、GNU ld 2.38、pahole 1.25；`repo` 为 Ubuntu 包 launcher 2.17（内部 repo 工具为当前 `.repo/repo` 新版）。内核编译使用的 Clang/LLD/objcopy 等来自清单固定的预编译工具链，而不是 Ubuntu 的 GCC。安装 `python-is-python3` 是为了兼容 `prepare_vendor.sh` 等脚本中对 `python` 的调用。

清单仓库的 [README.md](https://github.com/OnePlusOSS/kernel_manifest/blob/9429a781afe67f89689269575937bb457ca158d2/README.md) 给出的构建命令正是：

```text
./kernel_platform/oplus/build/oplus_build_kernel.sh kalama gki
```

目标公共内核仓库的 `README.md` 是 Android Common Kernel 的补丁提交规范；设备内核仓库的 `README.md` 同样如此，**没有额外的 OnePlus 构建说明**。构建命令来自 `kernel_manifest` 的 README 及 Ace 2 Pro 专用清单 `oneplus_ace2_pro_b.xml`。

---

## 4. 构建配置分析

### 4.1 官方入口调用链

```text
./kernel_platform/oplus/build/oplus_build_kernel.sh kalama gki
  └─ source kernel_platform/oplus/build/oplus_setup.sh kalama gki
  └─ source vendor/oplus/kernel/prebuilt/vendorsetup.sh   # 清单中缺少该文件；非致命，见第 6 节
  └─ ./kernel_platform/build/android/prepare_vendor.sh kalama gki
       ├─ ./build/brunch kalama gki
       │    └─ 生成 ./build.config:
       │         KERNEL_DIR=./msm-kernel
       │         . ./msm-kernel/build.config.msm.kalama
       └─ ./build/build.sh
            ├─ 混合构建：common/build.config.gki.aarch64 → GKI 内核
            ├─ 设备内核：msm-kernel/build.config.msm.kalama → 设备模块/DTB/镜像
            └─ 打包: vendor_dlkm / system_dlkm / super / boot / init_boot / vendor_boot 等
```

对应固定文件：

- [`kernel_platform/oplus/build/oplus_build_kernel.sh`](https://github.com/OnePlusOSS/android_kernel_modules_and_devicetree_oneplus_sm8550/blob/de57127e10013d7269e791b43b8fce6718896e70/kernel_platform/oplus/build/oplus_build_kernel.sh)
- [`oplus_setup.sh`](https://github.com/OnePlusOSS/android_kernel_modules_and_devicetree_oneplus_sm8550/blob/de57127e10013d7269e791b43b8fce6718896e70/kernel_platform/oplus/build/oplus_setup.sh)
- [`prepare_vendor.sh`](https://github.com/OnePlusOSS/android_kernel_modules_and_devicetree_oneplus_sm8550/blob/de57127e10013d7269e791b43b8fce6718896e70/kernel_platform/build/kernel/android/prepare_vendor.sh)
- [`brunch`](https://github.com/OnePlusOSS/android_kernel_modules_and_devicetree_oneplus_sm8550/blob/de57127e10013d7269e791b43b8fce6718896e70/kernel_platform/build/kernel/brunch)

`oplus_setup.sh` 的 `choose_platform kalama`、`choose_build_type gki` 被命令行参数直接确定；`choose_lto_type` 未传入第三个参数，不覆盖配置；`choose_target_build` 未传入第四个参数，默认 `all`，因此 `RECOMPILE_KERNEL=1`。脚本输出确认：

```text
target_type all RECOMPILE_KERNEL 1 OPLUS_BUILD_KO
```

未手工向脚本传递任何 LTO 选项；最终沿用源码 `gki_defconfig` 中的 `CONFIG_LTO_CLANG_FULL=y`。因此本次是**默认 Full LTO 的官方 GKI 构建**。

### 4.2 两层配置组合

| 层级 | 配置来源 | 作用 |
| --- | --- | --- |
| GKI 内核 | `common/arch/arm64/configs/gki_defconfig`，由 `common/build.config.gki.aarch64` / `build.config.gki` 驱动 | 生成通用 arm64 GKI 内核 `vmlinux`、`Image`、`Image.gz/lz4`、GKI 内建模块/system_dlkm 等 |
| 设备层 | `msm-kernel/build.config.msm.kalama` + `msm-kernel/build.config.msm.gki`；`DEFCONFIG=gki_defconfig`；`build_defconfig_fragments()` 追加 `arch/arm64/configs/vendor/kalama_GKI.config` | 生成 Kalama 设备内核模块、DTB/DTBO 和打包镜像；通过 `GKI_BUILD_CONFIG=common/build.config.gki.aarch64` 与 GKI 输出进行混合构建 |
| 最终产物配置 | 设备层应用 fragment 后的 `.config` | 最终 `Image`、设备模块、打包镜像及 KMI/ABI 检查所对应的配置 |

`build.config.msm.kalama` 明确设置：

- `MSM_ARCH=kalama`、`VARIANTS=(consolidate gki)`；
- `BOOT_IMAGE_HEADER_VERSION=4`、`BASE_ADDRESS=0x80000000`、`PAGE_SIZE=4096`；
- `BUILD_VENDOR_DLKM=1`、`PREPARE_SYSTEM_DLKM=1`、`BUILD_INIT_BOOT_IMG=1`、`SUPER_IMAGE_SIZE=0x10000000`、`TRIM_UNUSED_MODULES=1`；
- `VARIANT=gki` 时追加内核命令行 `nosoftlockup`；引入 `msm-kernel/build.config.msm.common` 和 `build.config.msm.gki`。

`build.config.msm.gki` 明确设置 `DEFCONFIG="gki_defconfig"`、`BUILD_BOOT_IMG=1`、`BUILD_INITRAMFS=1`、`BUILD_VENDOR_DLKM` 相关参数；`build_defconfig_fragments()` 在 `gki`/`consolidate` 变体下调用 `apply_defconfig_fragment ... vendor/kalama_GKI.config`；`gki` 变体使用 `GKI_BUILD_CONFIG=common/build.config.gki.aarch64`；并设置 `KMI_ENFORCED=1`、`KMI_SYMBOL_LIST_ADD_ONLY=1`、`MAKE_GOALS="modules dtbs"`。

### 4.3 实际生成的配置与与 Task 01 的交叉确认

配置生成实际完成。GKI 的中间 `.config` 与最终设备 `.config` 不是同一份：

| 配置文件 | SHA-256 | 说明 |
| --- | --- | --- |
| `kernel_platform/out/msm-kernel-kalama-gki/gki_kernel/common/.config` | `3b7cfcf27d6afc74bfe195aec42dd9c2b962b08e806987f457ed2c9bd08f57bd` | 纯 GKI 层配置 |
| `out/dist/.config`、`out/msm-kernel/.config`、`kernel_platform/out/msm-kernel-kalama-gki/dist/.config` | `c43f104db55808cf6a9cb39b32b363ff47de69da8c1d12cbb5e483fb59778459` | 三个文件哈希一致；最终设备层配置 |

最终 `.config` 的关键项（全部从实际产物读取）：

```text
# Linux/arm64 5.15.180 Kernel Configuration
CONFIG_LOCALVERSION=""
CONFIG_LTO_CLANG=y
CONFIG_LTO_CLANG_FULL=y
CONFIG_CFI_CLANG=y
CONFIG_MODULES=y
CONFIG_MODVERSIONS=y
CONFIG_BLK_INLINE_ENCRYPTION=y
CONFIG_BLK_DEV_DM=y
CONFIG_DM_CRYPT=y
CONFIG_DM_VERITY=y
CONFIG_F2FS_FS=y
CONFIG_FS_ENCRYPTION_INLINE_CRYPT=y
# CONFIG_DM_THIN_PROVISIONING is not set
```

对应 Task 01 的结论：

- `CONFIG_DM_THIN_PROVISIONING` 在本次固定基线的**最终配置里明确未启用**。这补上了 Task 01“公开片段未见启用、最终配置未知”的缺口；后续 dm-thin 移植必须修改配置并重新构建，不能假定现有产物已有 thin-pool。
- `CONFIG_BLK_DEV_DM=y`、`CONFIG_F2FS_FS=y`、`CONFIG_BLK_INLINE_ENCRYPTION=y`、`CONFIG_FS_ENCRYPTION_INLINE_CRYPT=y` 已在最终配置中；后续仍需加 P2 等代码修改。
- 生成的 `vmlinux` 版本串为：`Linux version 5.15.180-android13-8-o-gf73647f94c84 (build-user@build-host) ... #1 SMP PREEMPT Thu Mar 12 13:46:47 UTC 2026`。版本串中的 `gf73647f94c84` 与目标公共内核提交一致。

最终 `.config` 已保存为 [task-02-baseline.config](task-02-baseline.config)，供 Task 03 对比，不需要再从内存猜测基线配置。

### 4.4 预期产物 vs 实际产物

官方构建链和实际产物均确认包含：

- GKI：`Image`、`Image.gz`、`Image.lz4`、`vmlinux`、`System.map`、`Module.symvers`、`vmlinux.symvers`、`modules.builtin*`、`system_dlkm.img` 等。
- 设备内核/模块：大量 `.ko`、`modules.load`、`vendor_dlkm.modules.load`、`system_dlkm.modules.load`、`Module.symvers` 等。
- 设备树：`dtb.img`、各 Kalama 项目 `.dtb`/`.dtbo` 及合并后的 `dtbo.img`；**xigua 专用** `xigua-22851-dtbo.img` 和分解 overlay 在 `device/qcom/kalama-kernel/dtbs/`。
- 镜像打包：`boot.img`、`boot-gz.img`、`boot-lz4.img`、`boot-img.tar.gz`、`init_boot.img`、`vendor_boot.img`、`dtb.img`、`dtbo.img`、`vendor_dlkm.img`、`system_dlkm.img`、`super.img`（仅含 `vendor_dlkm`、`system_dlkm` 的动态分区镜像）。
- 头文件/ABI：`kernel-uapi-headers.tar.gz`、`kernel-headers.tar.gz`、`abi.xml`、`abi.prop`、`abi_symbollist`、`abi_symbollist.report`。
- 其他：`gki-info.txt`、`initramfs.img`/`ramdisk.gz`、`boot-gz.img`/`boot-lz4.img` 等。

**这些产物不是完整或已验证可启动、可刷写的 ROM；是否带签名/AVB、能否在真机通过校验均未验证。** 例如 `super.img` 只打包了 `vendor_dlkm` 与 `system_dlkm`，不包含 system/product 等完整 Android 分区；`init_boot.img` 实际只有 2,048 字节，不能仅凭文件名假设它包含完整可启动 ramdisk。

---

## 5. 实际执行过的命令

### 5.1 环境与源码同步

以下为实际执行的核心命令（PowerShell 调用 WSL 执行；完整脚本和日志已保存）：

```powershell
wsl --install -d Ubuntu-22.04 --no-launch --location E:\WSL\Ubuntu-22.04 --name Ubuntu-Ace2Pro
```

```bash
# 配置镜像网络与资源后，在 Ubuntu 内：
apt-get update
apt-get install -y --no-install-recommends build-essential bc bison flex libssl-dev libelf-dev libncurses-dev cpio rsync zip unzip xz-utils zstd lz4 device-tree-compiler repo ca-certificates
apt-get install -y --no-install-recommends python-is-python3 dwarves libfdt-dev

mkdir -p /home/builder/ace2pro-build
cd /home/builder/ace2pro-build
repo init -u https://github.com/OnePlusOSS/kernel_manifest \
  -b 9429a781afe67f89689269575937bb457ca158d2 \
  -m oneplus_ace2_pro_b.xml --depth=1 --no-repo-verify
repo sync -c -j8 --no-tags --no-clone-bundle --force-sync
repo manifest -r -o logs/manifest-resolved-after-sync.xml
```

说明：`repo init` 使用了 `--no-repo-verify`，`repo` 提示 launcher 不可写并自行更新 `.repo/repo` 工具；这是公开镜像可复现实验环境的操作，未修改任何内核源码。`repo manifest -r` 在同步前的初始化诊断中曾因项目尚未检出而失败，不影响随后 `repo sync`（退出 0）；正式快照是在同步后生成的。

### 5.2 官方基线构建命令

工作目录为 `/home/builder/ace2pro-build`，实际执行的命令是：

```bash
taskset -c 0-11 ./kernel_platform/oplus/build/oplus_build_kernel.sh kalama gki
```

用 `time` 包装的完整命令与输出日志见 [scripts/task-02-build-official.sh](../scripts/task-02-build-official.sh)、[task-02-build.log.gz](task-02-build.log.gz)。`taskset -c 0-11` 只限制并行 CPU 数量（`nproc=12`，避免 24 个并发任务造成内存压力），不改变源码或内核功能；未传入任何 LTO 覆盖参数，实际为源码配置中的 Full LTO。

实际进程摘要（来自 `/usr/bin/time -v`）：

```text
Elapsed (wall clock) time (h:mm:ss or m:ss): 1:04:09
Maximum resident set size (kbytes): 11030676
Exit status: 0
```

构建过程输出：

```text
start date:2026_12_23 22:20:51
end date:2026_12_23 23:25:00
build total time: 01:04:09 (hh:mm:ss)
BUILD_EXIT_CODE=0
```

---

## 6. 遇到的错误、警告及处理过程

### 6.1 构建前的环境/网络问题

| 现象 | 原因 | 处理与结果 |
| --- | --- | --- |
| WSL 的 `wsl --status` 提示不镜像 localhost 代理；WSL 内 `git ls-remote` 报 `GnuTLS recv error (-110)` | Windows 代理仅监听 `127.0.0.1:7897`，WSL NAT 模式无法访问宿主 loopback | 设置 `.wslconfig` 的 `networkingMode=mirrored`、内存/swap 后 `wsl --shutdown`；重试 GitHub HTTPS 与 `git ls-remote` 成功，随后 `repo sync` 退出 0。 |
| 初始 WSL 中没有 Ubuntu 可用环境（只有残留的 `Ubuntu Installing`） | 未完成安装 | 新建独立的 `Ubuntu-Ace2Pro`（Ubuntu 22.04）并使用它；未触碰残留 distro 的数据。 |
| 主机缺少 make/clang 等工具 | Windows 原生环境不符合官方构建脚本/工具链要求 | 不在 Windows 原生强行编译，改用 WSL2 Linux 环境。 |

### 6.2 官方构建脚本的非致命问题（构建最终仍退出 0）

| 日志现象 | 影响判断 | 处理 |
| --- | --- | --- |
| `vendor/oplus/kernel/prebuilt/vendorsetup.sh: No such file or directory` | 该文件不在固定的公开 `android_kernel_modules_and_devicetree_oneplus_sm8550` 分支中；脚本没有 `set -e`，`source` 失败后继续。**是否因此没有执行某个厂商预编译环境设置、是否缺少某些预编译基带/厂商模块，尚未确认。** | 未伪造/修改官方文件；保留日志，按原脚本继续。此项列入未解决问题。 |
| `mktemp: failed to create directory via template '/home/builder/ace2pro-build/out/target/product/kalama/tmp.XXXXXXXXXX': No such file or directory` | `ANDROID_PRODUCT_OUT` 的父目录尚未创建；脚本继续执行，随后创建并写入 `out/target/product/kalama/obj`。未阻断内核/镜像生成。 | 保留警告，不改官方脚本；在最终报告中记录。 |
| `./build/build.sh: line 774: [: : integer expression expected`（及 781 行） | PGO 相关环境变量为空，导致测试表达式告警；实际日志 `kpgo disabled`，PGO 关闭。 | 非致命，无需设置 PGO；记录。 |
| `ld.lld: warning: stack frame size (...) exceeds limit (...) in function ...`（如 `proc_stune_boost_read`、`cpu_info_read`、`proc_algo_version_read`、`touchpanel` 相关函数等） | 链接器对若干厂商模块/函数发出栈帧超限警告，未阻止链接。它们是否影响真机运行属于后续验证范围，本阶段不修改源码。 | 保留警告；不当作错误也不当作已解决。 |
| DTB overlay merge 多处 `WARNING: Could not apply [kalama-mm-...] ... to any devicetrees` | 官方构建同时编译 Kalama 多个项目（aston/salami/benz/xueying 等）的 overlay；部分通用或非 xigua overlay 与当前基底不匹配，日志中也确实生成了 xigua 的 overlay 和 `xigua-22851-dtbo.img`。 | 非致命；只将 xigua 相关产物列入本机候选，未做真机验证。 |
| `cp: warning: source file '.../horae_shell_temp.ko' specified more than once` | 打包外部 OPlus 模块阶段出现重复副本；未影响进程退出码。 | 记录，后续比较 stock 模块列表时确认重复来源。 |

### 6.3 官方打包脚本的源码树副作用（已恢复）

`prepare_vendor.sh` 在成功打包阶段执行 Android tree 清理，`find ... -name Android.mk -o -name Android.bp ... -delete`。构建完成后检查发现，`kernel_platform/common` 与 `kernel_platform/msm-kernel` 各有一个跟踪文件 `drivers/staging/greybus/tools/Android.mk` 被该官方脚本删除；其余跟踪文件无变化。构建完成后已分别执行：

```bash
git -C kernel_platform/common checkout -- drivers/staging/greybus/tools/Android.mk
git -C kernel_platform/msm-kernel checkout -- drivers/staging/greybus/tools/Android.mk
```

恢复后三个工作树的已跟踪文件状态为空，`HEAD` 保持三个固定提交。该副作用来自官方脚本，不是人工编辑源码；确认构建产物不依赖这两个被清理的 Android.mk 文件在最终工作树中的状态。

### 6.4 构建资源观察

- `taskset -c 0-11` 将并发任务限制为 12；即便如此，Full LTO 的 `ld.lld` 阶段仍约运行数十分钟，并占用约 10 GiB RSS；构建期间观察到 WSL 交换空间使用最高约 13 GiB。
- 构建前可将 `.wslconfig` 的 `memory` 提高到 12GB、`swap` 设为 24GB；如果宿主机内存更少，建议在独立环境用官方支持的 `thin` LTO 选项重跑（本次未使用该选项，结果以默认 Full LTO 为准）。
- 未因资源问题失败；最终构建正常退出 0。

---

## 7. 构建结果和产物清单

### 7.1 产物位置

所有产物保留在 WSL 的独立工作区（未复制进官方源码仓库）：

```text
/home/builder/ace2pro-build/out/dist/                        最终整理后的产物（约 1.4 GiB）
/home/builder/ace2pro-build/kernel_platform/out/msm-kernel-kalama-gki/dist/  设备内核 dist
/home/builder/ace2pro-build/kernel_platform/out/msm-kernel-kalama-gki/gki_kernel/dist/  GKI dist
/home/builder/ace2pro-build/device/qcom/kalama-kernel/        Android 面向的设备内核输出目录
/home/builder/ace2pro-build/device/qcom/kalama-kernel/dtbs/   其中包含 xigua-22851-dtbo.img
/home/builder/ace2pro-build/out/msm-kernel/                   最终设备内核构建对象与 Module.symvers
/home/builder/ace2pro-build/logs/                             本次日志与校验清单
```

Windows 访问路径：`\\wsl.localhost\Ubuntu-Ace2Pro\home\builder\ace2pro-build\`。**这些是构建产物，不是已验证可启动/可刷写的发行包。**

### 7.2 关键文件大小与 SHA-256

以下均来自 `out/dist/`（除特别注明外）；完整清单见 [task-02-artifacts.sha256](task-02-artifacts.sha256) 和 [task-02-artifact-summary.txt](task-02-artifact-summary.txt)。

| 产物 | 大小（bytes） | SHA-256 |
| --- | ---: | --- |
| `Image` | 47,860,224 | `1647eea2742a8fa026d53ae614be84741ccebb635c1948e5ed5e2ad67b242bd9` |
| `Image.gz` | 21,714,756 | `fda9e4405b6eff9071abe85d58887e4685955848b36f7fb52df8c4402bf5eff8` |
| `Image.lz4` | 25,234,649 | `0ad383291e3805beb850d612d9c189c633dff02432e09ce89a886515c27b964e` |
| `vmlinux` | 474,555,312 | `1223f58cf40cb1a494095b0ed16eabd0ccebb615148362f2d273ab60415ae126` |
| `System.map` | 7,481,151 | `773fbf44e0868af6778a3cb686e852d852ea6f52af2ccfe879e2817826c33335` |
| `Module.symvers` | 715,442 | `2c58cf40c6cef280d619527718ddfe011d2c5e59e971d0d93ff5d5209cd8cc61` |
| `.config` | 227,353 | `c43f104db55808cf6a9cb39b32b363ff47de69da8c1d12cbb5e483fb59778459` |
| `gki-info.txt` | 133 | `22d5c8b0791976ca0431aad463dc3f5d67edf27af85de87a68317e3f14dc17aa` |
| `boot.img` | 47,865,856 | `9a50f6507408ef4c471751020b9d3f7620fc8199151415cce785f4614b90bf2f` |
| `dtb.img` | 2,057,321 | `89c27a900ca09444f162fdaea5c9c8b563331bc0dcb9e5425fc0e73481a6b4be` |
| `dtbo.img`（通用合并） | 2,161,232 | `6db53a602f670de71979f71d81553226768401d2c5d061d777dce223e069ff6b` |
| `vendor_boot.img` | 4,935,680 | `f0f21c594ea856165a18dbd5375e24aa94765d4d10a24c94a904a4718e491046` |
| `init_boot.img` | 2,048 | `176bb0eeb3bd2b18a1f60d0501c0d80c2c6cfb1114b451df2f1799b58bec942a` |
| `vendor_dlkm.img` | 44,261,376 | `127e93636a3b91129364a770feaa59523180c494fd3b937ea90fea74d0dd2856` |
| `system_dlkm.img` | 352,256 | `968963cb434cd9056f7d3c79054f64ff0618eb782eb3933e87083553f746ebed` |
| `super.img` | 44,732,604 | `cebdada794658931a2a8634eb5f858348e11414d2dea0a128d5b37de3b06d2bc` |
| `xigua-22851-dtbo.img`（位于 `device/qcom/kalama-kernel/dtbs/`） | 1,626,314 | `2c4034b8779937ab9718e5d8458e111cdc0f535a17f30516c4b26b257dc839ab` |

其他已确认存在的产物还包括：

- `boot-gz.img`（47,185,920 bytes，哈希 `7d622312...`）、`boot-lz4.img`（53,477,336 bytes，哈希 `afa27c67...`）、`boot-img.tar.gz`（65,558,701 bytes）、`gki_certification_tools.tar.gz`、`initramfs.img`、`ramdisk.gz`、`kernel-headers.tar.gz`、`kernel-uapi-headers.tar.gz`。
- `abi.xml`（14 MiB）、`abi.prop`、`abi_symbollist`、`abi_symbollist.report`。
- `out/dist/xigua-22851-kalama-overlay.dtbo`（153,877 bytes，SHA-256 `159ef701...`）与 `xigua-22851-kalama-overlay-EVB.dtbo`（154,793 bytes，SHA-256 `56bc907a...`）；`device/qcom/kalama-kernel/dtbs/` 中还有 6 个 xigua 专用带 board-id 的合并 overlay `.dtbo`。
- GKI dist 下的 `vmlinux.symvers`、`modules.builtin`、`modules.builtin.modinfo`、`zram.ko`、`zsmalloc.ko`、`system_dlkm.img` 等。
- `out/dist/modules.load`（146 行）、`vendor_dlkm.modules.load`（292 行）、`system_dlkm.modules.load`（2 行）；`.ko` 文件总数 439。

### 7.3 产物类型检查（只读）

对实际文件使用 `file` 的识别结果：

```text
out/dist/Image:           Linux kernel ARM64 boot executable Image, little-endian, 4K pages
out/dist/vmlinux:         ELF 64-bit LSB pie executable, ARM aarch64, version 1 (SYSV), statically linked, with debug_info, not stripped
out/dist/boot.img:        Android bootimg, kernel
out/dist/init_boot.img:   Android bootimg, page size: 2048
out/dist/dtb.img:         Device Tree Blob version 17
out/dist/vendor_boot.img: data
out/dist/vendor_dlkm.img: Linux rev 1.0 ext2 filesystem data, volume name "vendor_dlkm"
out/dist/system_dlkm.img: Linux rev 1.0 ext2 filesystem data, volume name "system_dlkm"
out/dist/super.img:       Android sparse image, version 1.0, 65536 x 4096-byte output blocks
```

`super.img` 的构建日志明确只 `Adding .../vendor_dlkm.img` 和 `.../system_dlkm.img`。`init_boot.img` 很小（2,048 bytes），未验证其是否包含完整 init_boot ramdisk。`vendor_boot.img` 的 `file` 识别为 `data`，不属于错误；其完整结构、签名及与真实设备的匹配度留待后续检查。

### 7.4 验证边界（明确区分）

| 验证层级 | 状态 | 证据/限制 |
| --- | --- | --- |
| 仅完成源码阅读 | 已完成 | 见 Task 01、Task 02 报告 |
| 已完成配置生成 | **是** | GKI `.config` 与最终设备 `.config` 已生成并读取 |
| 已完成对象编译 | **是** | 全量构建日志中有 `CC`、`AR`、`LD [M]`、`.mod.o` 等输出 |
| 已完成完整链接 | **是** | 已生成 `vmlinux`、`Image`、`System.map`、模块与 KMI/ABI 清单 |
| 已获得可供后续研究的构建产物 | **是** | 上述 WSL 路径和校验清单；可以用于 Task 03 的后续差量构建研究 |
| 已验证镜像能在真机启动 | **否** | 未刷入、未解锁、未连接设备；镜像签名/AVB 与 stock 兼容性未验证 |
| 已完成第二次从零干净重建 | **否** | 只有一次完整干净构建；位级可复现性尚未验证 |

---

## 8. 尚未解决的问题

1. **缺少 `vendor/oplus/kernel/prebuilt/vendorsetup.sh`**：固定公开清单的 modules 仓库中不存在该文件，官方脚本 `source` 失败但继续；需向 OnePlus/社区核对官方构建是否另有未公开/私有预编译仓库，或该文件是否为可选。是否因此缺少某些厂商预编译模块或环境变量，未知。
2. **目标镜像与 stock 的模块/启动链完整性未比较**：本次只验证官方脚本生成产物；未取得同版本 stock 的 `/vendor/lib/modules`、`vendor_boot`、`init_boot` 等清单对比，不能声称 439 个 `.ko` 覆盖了真机所需全部模块。
3. **`init_boot.img` 仅 2,048 bytes**：其是否满足目标设备设计、是否需要额外通用 ramdisk/打包步骤，需要对照目标固件和完整 Android 构建流程；本次不判断。
4. **`vendor_boot.img`/`boot.img`/`dtbo.img` 的设备适配性未知**：官方构建同时生成多个 Kalama 项目的 DTB/DTBO；`out/dist/dtbo.img` 中合并了多个项目的通用 overlay，而 xigua 专用完整镜像是 `device/qcom/kalama-kernel/dtbs/xigua-22851-dtbo.img`。实际刷机应使用哪个文件、是否需替换 stock 镜像的某些部分，超出本阶段范围。
5. **没有签名/AVB/解锁与真机加载验证**：本次构建产物没有在目标机启动，也没有验证与 OnePlus 签名、AVB、vendor_boot header、bootconfig、KMI/CRC 的实际运行时兼容。
6. **部分警告未排查**：`ld.lld` 栈帧超限警告、重复 `horae_shell_temp.ko`、若干无关项目 DTB overlay 警告、PGO 空变量表达式告警。它们没有阻止构建，但会影响“与官方发布产物的完整性等同”的判断。
7. **未做第二次干净重建**：本报告给出了固定输入、命令、配置和校验值，但未验证差量/二次构建是否逐字节得到相同产物；`SOURCE_DATE_EPOCH` 等可复现因素需要另行验证。
8. **资源要求较高**：Full LTO 的最大 RSS 约 10.52 GiB，交换空间观察峰值约 13 GiB，总时长约 64 分钟。资源较少的机器上的官方可行替代为脚本支持的其他 LTO 档位；本次未验证薄 LTO 或其他配置的产物/耗时。
9. **源码树的官方打包清理副作用**：`prepare_vendor.sh` 在临时构建树删除了两个 Android.mk，虽然已恢复且未触碰上游仓库，后续自动化构建应使用一次性检出或记录该行为，避免误认为工作树始终无变化。

---

## 9. 对下一阶段的建议

1. **Task 03 可以直接从这个基线产物开始做差异实验**：保留本次 `.config` 和 `out/dist` 哈希，另建工作树或至少新建 `out` 路径，仅按 Task 01 的 A 类范围评估配置开启 `CONFIG_DM_THIN_PROVISIONING`（及依赖）的增量/重建影响。本阶段不执行该变更。
2. **优先补齐官方构建环境缺口**：确认 `vendor/oplus/kernel/prebuilt/vendorsetup.sh` 的来源或是否需要；在未确认前，把当前产物定义为“公开源码可构建的基线”，而不是“等同官方出厂构建”。
3. **做一次完整的 stock 对照审计**（另立任务）：从目标固件获取模块清单、分区镜像信息、init_boot/vendor_boot/dtbo 处理方式，对比本次构建产物；在此之前不要刷写任何产物。
4. **资源策略**：后续若重复构建，建议使用干净输出目录并保留 Full LTO 原始基线；若需要快速迭代，把官方 `thin` LTO 作为单独标记的构建变体，不要与 Full LTO 基线哈希混在一起。
5. **记录构建可复现性**：下一阶段只改变一个变量（例如启用 dm-thin 配置），分别记录配置生成、对象编译和链接是否成功；本次的 [task-02-baseline.config](task-02-baseline.config) 可作为 before 对照。
6. **不要将本次成功外推到 Task 01 的补丁兼容性**：本次验证的是未改源码、未启用 dm-thin 的官方基线；P2/P16-0002 等仍需后续编译与运行验证。

---

## 附录：可复现证据文件

- [task-02-resolved-manifest.xml](task-02-resolved-manifest.xml) — `repo manifest -r` 解析后的 16 个仓库及固定提交。
- [task-02-baseline.config](task-02-baseline.config) — 最终构建使用的 `.config`（原始 227,353 bytes）。
- [task-02-build.log.gz](task-02-build.log.gz) — 官方构建完整 stdout/stderr 日志（gzip，约 122 KB）。
- [task-02-artifact-summary.txt](task-02-artifact-summary.txt) — 产物目录检查、关键值、工具/源码哈希摘要。
- [task-02-artifacts.sha256](task-02-artifacts.sha256) — 关键产物的 SHA-256。
- [scripts/task-02-build-official.sh](../scripts/task-02-build-official.sh) — 本次调用的官方命令包装脚本（只做环境变量/日志/时间统计，不修改源码）。

本报告所有构建结论均来自 2026-12-23 在独立 WSL 工作区实际执行的构建；没有刷机、没有真机、没有修改官方远程仓库。
