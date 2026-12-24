# Task 04：OnePlus Ace 2 Pro 真机只读审计

> 时间：2026-12-24 晚间（Asia/Shanghai）  
> 设备：OnePlus Ace 2 Pro（PJA110 / `xigua`，SM8550）  
> 方式：用户已连接设备；通过**已有的 root ADB**执行只读命令。  
> **没有解锁、没有刷入、没有重启到 fastboot、没有改动 GPT/userdata/metadata/init_boot 或任何设备文件；没有写入设备临时目录。没有读取个人文件内容。**  
> 本报告涉及设备/固件标识，已省略序列号、MAC、磁盘/分区 GUID 等唯一标识；原始 GPT dump 仅保存在本机临时目录，不提交到研究仓库。

## 1. 结论摘要

**审计结论：设备本身已解锁且已有 KernelSU root，但仍不能使用 Task 03 的构建产物刷机；目前建议暂停真机写入，转向“获取匹配的 Android 17 内核源码 / 重新设计真实 GPT 布局”两条离线路线。**

三个硬发现：

1. **实际运行系统比研究基线新**：设备是 **Android 17 / `PJA110_17.0.2.301(CN01)`**，运行内核 `5.15.180-android13-8-o-01179-g408877dae2c9`；Task 02/03 的固定公开源码是 Android 16 分支 `f73647f94c84`。实际内核提交/版本串与公开分支不一致，实际内核配置还含目标构建缺少的两个特性（`ARCH_SUPPORTS_PGO_CLANG`、`OPLUS_FEATURE_SCHED_DDL`），且设备内核为 **Full LTO**，而 Task 03 实验产物为 **Thin LTO**。因此 Task 03 产物不能当作同基线/可直接替换的可启动镜像。
2. **Bootloader 解锁状态并非 getprop 所示**：`getprop` 读出 `verifiedbootstate=green`、`flash.locked=1`，但 `/proc/bootconfig` 明确给出 `androidboot.verifiedbootstate = "orange"`。系统中有 KernelSU 及若干 root 模块（包括 Play Integrity/TrickyStore 类伪装模块），因此 `green/locked` 属性明显是被伪装后的值，**不可作为锁定依据**。本次没有重启进 fastboot，也没有改动解锁状态。
3. **真实 GPT 不符合参考布局工具假设**：`sda`（userdata UFS LUN）的 GPT 主/备份表完整有效，14 个分区从 LBA 6 到 LBA 123812858 **连续铺满，没有空闲空间**。`super` 是 LBA 8712–3940871、`userdata` 是 LBA 4031212–123812858；两者之间还夹着 `vbmeta_system_a/b`、`vbmeta_vendor_a/b`、`metadata`、`rawdump`、`splash_odm` 七个分区。参考框架 `propose_thin_a_layout.py` 的“super 后紧邻 userdata / 从 userdata 前部划出 thin 分区”前提在这里不成立；任何分区调整都必须重新设计，并且不能碰现有加密 `metadata`（64 MiB，已用 80%）或盲目覆盖 `rawdump`/`splash_odm`。

**当前验证边界：** 本阶段只做了真机只读审计；未运行任何 Task03 目标镜像，未验证签名/AVB、硬件 inline crypto/FBE、unlock/刷机恢复、分区变更或 F2FS 扩容/缩小。设备保持原状。

---

## 2. ADB、系统与 root 状态

- ADB：已授权，`adb devices` 列出设备 `product:PJA110 model:PJA110 device:OP5943L1`（序列号在公开证据中省略）。
- 身份：`adb shell id` 返回 **`uid=0(root)`，SELinux 上下文 `u:r:ksu:s0`**，`getenforce` 为 `Enforcing`，`/data/adb/ksu` 存在。说明设备当前已经有 **KernelSU root 环境**；这是本次只读审计能够读取 GPT 和 `/proc/bootconfig` 的原因。研究过程没有安装、修改或重配 root。
- 发现 root 环境中有多个模块（包括 Play Integrity/TrickyStore 类模块）；只用于解释属性伪装，不在公开证据中列举个人 root 配置。

### 2.1 系统/固件属性

| 属性 | 值 |
| --- | --- |
| 品牌 / 型号 / 设备代号 | OnePlus / PJA110 / OP5943L1 |
| Android 版本 / SDK | **17 / 37** |
| 显示版本 | **PJA110_17.0.2.301(CN01)** |
| 构建增量 | `B.3e2f3d0-1859d0c-1859d08` |
| 安全补丁 | **2026-12-01** |
| 构建日期 | 2026-11-26 15:10:44 CST |
| Build fingerprint | `OnePlus/PJA110/OP5943L1:17/CP2A.260605.016/B.3e2f3d0-1859d0c-1859d08:user/release-keys` |
| Build 类型 / 启动完成 | `user` / `sys.boot_completed=1` |
| 硬件平台 | `ro.boot.hardware=qcom`，`androidboot.prjname="22851"`（与 `xigua` 项目号一致） |
| 当前槽位 | **`_a`**（`ro.boot.slot_suffix=_a`） |
| 加密状态 | `ro.crypto.state=encrypted`，`ro.crypto.type=file`，`ro.crypto.metadata.enabled=true` |

### 2.2 实际运行内核

```text
uname: Linux 5.15.180-android13-8-o-01179-g408877dae2c9 #1 SMP PREEMPT Tue Jun 9 13:04:38 UTC 2026 aarch64
编译器: Android (8508608, based on r450784e) clang 14.0.7，LLD 14.0.7
```

与 Task 02/03 目标基线的差异：

| 项目 | Task 02/03 目标（固定公开源码） | 真机实际运行 |
| --- | --- | --- |
| 源码分支 | `oneplus/sm8550_b_16.0.0_ace_2_pro`（Android 16） | 公开仓库没有对应 Android 17 分支；设备为 Android 17 |
| 内核版本串 | `5.15.180-android13-8-o-gf73647f94c84`（Task02）／Task03 为 `…gf73647f94c84-dirty` | `5.15.180-android13-8-o-01179-g408877dae2c9` |
| 内核提交标识 | `f73647f94c84` | `408877dae2c9`（不是 `f736…`） |
| 构建时间 | Task02 内核串 `Thu Mar 12 13:46:47 UTC 2026` | `Tue Jun 9 13:04:38 UTC 2026` |
| LTO 模式 | Task02 默认 Full LTO；Task03 为 Thin LTO | 实际配置 `CONFIG_LTO_CLANG_FULL=y`、`CONFIG_LTO_CLANG_THIN` 未设置 |

补充核查（2026-12-24）：

- 在固定公开 common 源码树的本地 git 对象中 `408877dae2c9` **不存在**。
- GitHub API 对三个 OnePlusOSS sm8550 源码仓库的公开分支列表：common 12 个、device 19 个、modules 19 个；可见最新均为 `oneplus/sm8550_b_16.0.0_*` 系列（包括 Ace 2 Pro 的 `b_16.0.0_ace_2_pro`），**没有 Android 17/`b_17` 分支**。
- 对 GitHub API 查询该短 SHA 的 commit 返回 HTTP 422（不是有效的公开分支提交查询结果）；结合版本串和分支列表，足以说明：**不能把当前实际内核当作 Task03 目标源码的同构建。**

> 注意：这不等同于“设备内核一定是私有源码”；也可能 OnePlus 尚未发布 Android 17 对应源码，或该设备正在运行 OEM/运营商版本的内核。无论原因如何，现有公开固定基线不能覆盖这台实际设备。

### 2.3 实际内核配置（`/proc/config.gz`）

设备 root 可读 `/proc/config.gz`（41,395 bytes gzip，未压缩约 6,996 行）；已保存为 [device-gki-config.gz](task-04-evidence/device-gki-config.gz)。关键值：

```text
# CONFIG_DM_THIN_PROVISIONING is not set
CONFIG_DM_DEFAULT_KEY=y
CONFIG_DM_CRYPT=y
CONFIG_BLK_DEV_DM=y
CONFIG_F2FS_FS=y
CONFIG_FS_ENCRYPTION=y
CONFIG_FS_ENCRYPTION_INLINE_CRYPT=y
CONFIG_BLK_INLINE_ENCRYPTION=y
CONFIG_BLK_INLINE_ENCRYPTION_FALLBACK=y
CONFIG_LTO_CLANG=y
CONFIG_LTO_CLANG_FULL=y
# CONFIG_LTO_CLANG_THIN is not set
CONFIG_CFI_CLANG=y
CONFIG_MODVERSIONS=y
CONFIG_IKCONFIG_PROC=y
```

- **实际设备当前也没有启用 dm-thin**，与 Task01/Task02 静态结论一致；但实际内核的 dm-default-key、inline crypto、F2FS 全部已启用。
- 与 Task02 的 GKI-only 生成配置（同为 6,996 行）比较，实质差异只有 3 项：
  - `CONFIG_ARCH_SUPPORTS_PGO_CLANG`：设备 `y`，Task02 `n`；
  - `CONFIG_OPLUS_FEATURE_SCHED_DDL`：设备 `y`，Task02 `n`；
  - `CONFIG_UNUSED_KSYMS_WHITELIST`：均指向 `abi_symbollist.raw`，但设备构建根路径不同。
- Task03 相对 Task02 的 GKI 配置改动是 `DM_THIN_PROVISIONING`/`DM_PERSISTENT_DATA`/`DM_BIO_PRISON` 由未启用变为 `=y`，以及 Full LTO → Thin LTO。完整差异见 [config-delta-vs-task02-gki.txt](task-04-evidence/config-delta-vs-task02-gki.txt)。
- 配置高度接近不能替代源码 commit 一致：内核 build ID/hash、模块 vermagic、KMI/CFI/LTO 布局和厂商 DTB 均可能不同；Task03 的 Thin LTO 产物也与实际 Full LTO 不一致。

### 2.4 Bootloader 解锁状态

- `getprop ro.boot.verifiedbootstate` → `green`；`getprop ro.boot.flash.locked` → `1`。
- **但 `/proc/bootconfig` → `androidboot.verifiedbootstate = "orange"`**；`androidboot.slot_suffix = "_a"`。
- `ro.oem_unlock_supported=1`。
- 解释：`orange` 表示 Bootloader 处于解锁的 verified boot 状态；getprop 的 `green/locked` 与此矛盾。root 环境中存在完整性伪装模块，因此应把 getprop 的 green/locked 视为**不可信的软件伪装**。本次据 `/proc/bootconfig` 判断设备**已经解锁**；没有重启到 fastboot 验证，也没有执行任何解锁命令。
- KernelSU 通常在已解锁设备上通过修补 `init_boot` 实现；本次实际 `init_boot_a` 为 8 MiB 分区、内含 2,863,730 bytes ramdisk。**不要覆盖 `init_boot_a` 或破坏现有 root**，除非明确接受失去 root 并可恢复。

---

## 3. 真实 GPT 布局（userdata UFS LUN）

从 `/dev/block/sda` 只读读取 primary/backup GPT 并在本机解析；主备份头及 entries CRC 均通过，备份 entries 与 primary **完全一致**。逻辑块大小 **4096 bytes**；磁盘总大小 `990,502,912 × 512 = 507,137,490,944` bytes（约 472.3 GiB），last usable LBA `123812858`，备份头 LBA `123812863`。原始 GUID/UUID 不公开；脱敏表在 [sda-gpt-summary.txt](task-04-evidence/sda-gpt-summary.txt)。

| idx | 名称 | 起始 LBA | 结束 LBA | 大小 |
| --- | --- | --- | --- | --- |
| 0 | `ssd` | 6 | 7 | 8,192 bytes |
| 1 | `persist` | 8 | 8199 | 32 MiB |
| 2 | `misc` | 8200 | 8455 | 1 MiB |
| 3 | `keystore` | 8456 | 8583 | 512 KiB |
| 4 | `frp` | 8584 | 8711 | 512 KiB |
| 5 | **`super`** | **8712** | **3,940,871** | **16,106,127,360 bytes（15 GiB）** |
| 6 | `vbmeta_system_a` | 3,940,872 | 3,940,887 | 65,536 bytes |
| 7 | `vbmeta_system_b` | 3,940,888 | 3,940,903 | 65,536 bytes |
| 8 | `vbmeta_vendor_a` | 3,940,904 | 3,940,919 | 65,536 bytes |
| 9 | `vbmeta_vendor_b` | 3,940,920 | 3,940,935 | 65,536 bytes |
| 10 | **`metadata`** | **3,940,936** | **3,957,319** | **64 MiB** |
| 11 | `rawdump` | 3,957,320 | 4,022,855 | 256 MiB |
| 12 | `splash_odm` | 4,022,856 | 4,031,211 | 34,226,176 bytes |
| 13 | **`userdata`** | **4,031,212** | **123,812,858** | **490,625,626,112 bytes（约 456.93 GiB）** |

关键关系：

- GPT 中 **无空洞、无未分配尾部空间**：`userdata` 一直延伸到 last usable LBA，LBA 尾部无空闲。
- `super` 结束后立即是 `vbmeta_system_a`，**不是 `userdata`**。`super` 与 `userdata` 之间夹着 7 个分区（见上表 idx 6–12）。
- `/dev/block/by-name`：`super -> sda6`、`metadata -> sda11`、`userdata -> sda14`。
- active slot `_a` 启动链：`boot_a -> sde13`、`init_boot_a -> sde32`、`vendor_boot_a -> sde24`、`dtbo_a -> sde17`、`recovery_a -> sde28`、`vbmeta_a -> sde16`、`vbmeta_system_a -> sda7`、`vbmeta_vendor_a -> sda9`。

### 3.1 对参考布局工具的影响

参考 `storage/thin_a_layout.py`（固定参考仓库 `ab54658…`）的 `propose()` 第 269–270 行明确要求：

```python
if se+1!=us or ue!=last:
    raise ValueError('only contiguous super then final userdata replacement is supported')
```

本机 `se=3,940,871`、`us=4,031,212`，因此这一检查立即失败；该函数只支持“super 后紧邻 final userdata”的替换布局，并且返回 `deployable=False`、`requires_data_recreation=True`（布局提案本身即声明需要重建/重新部署数据；本机 GPT entries 中有 18 个全零空项，空 entry 数量不是问题，真正阻塞是空间/分区语义前提）。本机真实布局：

```text
super | vbmeta_system_a | vbmeta_system_b | vbmeta_vendor_a | vbmeta_vendor_b | metadata | rawdump | splash_odm | userdata
```

因此不能直接运行参考布局提案并按其分区表写入。需要重新设计。可选方向（**全部未执行、未授权写机**）：

1. **从 userdata 尾部缩小**：保持 `userdata` 起点 LBA 4031212 不变，将末尾 LBA 缩短，在尾部新增 thin pool/data/metadata 等分区。这需要 F2FS 缩小/备份方案，且需要修改参考工具/fstab/分区发现逻辑；对现有 224 GiB 数据风险高。
2. **从 userdata 前部切出**：要让 userdata 起点后移，必须整体搬迁其 F2FS 文件系统（相当于备份、重建、恢复），不是改 GPT 表项即可。
3. **复用现有分区**：不能盲目复用 `metadata`（当前 F2FS 且存放加密密钥目录）、`rawdump`（OEM raw dump 分区）或 `splash_odm`（开机图片），除非有 OEM 语义和可恢复性证据。本次不删除、不缩小、不覆盖它们。

### 3.2 userdata / metadata 实际使用情况与加密栈

- `/data`：`/dev/block/dm-17`，F2FS，挂载选项含 `inlinecrypt`、`fsync_mode=nobarrier`、`compress_algorithm=lz4` 等；`dm-17` 的 slave 为 **`/dev/block/sda14`**。
- `df -k`：userdata 总量 `479,124,540 KiB`、已用 `234,494,232 KiB`、可用 `244,630,308 KiB`（约 49% used、233 GiB 可用）。这表示**大量真实用户数据**；缩小/重建/擦除 userdata 前必须完整备份并验证恢复，本次没有写入。
- `/metadata`：`/dev/block/sda11`，F2FS；总量 `63,472 KiB`、已用 `50,412 KiB`、可用 `13,060 KiB`（**80% used**）。它是独立于 userdata 的关键元数据分区，极可能保存 FBE 元数据/密钥目录，**不能当空闲空间使用或重排其表项**。
- `/vendor/etc/fstab.qcom` 中 `/data` 行（节选）：

```text
fileencryption=aes-256-xts:aes-256-cts:v2+inlinecrypt_optimized+wrappedkey_v0
keydirectory=/metadata/vold/metadata_encryption
metadata_encryption=aes-256-xts:wrappedkey_v0
```

说明实际设备已使用 Android 现代 FBE/wrapped-key 与 inline crypto 路径；这更要求 P2 的 inline crypto flags 和目标 UFS/ICE 行为必须在**匹配的 5.15 内核**上验证，不能把 WSL 主机 lab 结果当作真机证据。

---

## 4. active slot 启动链只读哈希与头信息

已读取 active slot `_a` 的只读分区哈希（不提取、不发布原始镜像）：

| 分区 | 分区容量/大小 | SHA-256 |
| --- | --- | --- |
| `boot_a` | 201,326,592 bytes（192 MiB 分区容量） | `8fae12606bd4d31bdbcec599901dde617800264880751bc2ac828e353ba98954` |
| `init_boot_a` | 8,388,608 bytes（8 MiB） | `00cc071b04d39b8add8ae1128f4b1a58d6a5855601e6d6213295ab804e9a3d2d` |
| `vendor_boot_a` | 201,326,592 bytes（192 MiB 容量） | `f72d30c9c24a7a7122cc9da619dccc1ceb24d6d7d939c0b7e8abf113b8e1eaea` |
| `dtbo_a` | 25,165,824 bytes（24 MiB） | `2b61be62418c302415b57d46211e290fa1d370fcdecbca3d580dd0721d6ea2f5` |
| `recovery_a` | 104,857,600 bytes（100 MiB） | 未计算（只读大小） |
| `vbmeta_a` | 65,536 bytes | `f18386011fbedc79fb25dabf218c47142a10f429ebdf9f8e92f241cfba6f38da` |
| `vbmeta_system_a` | 65,536 bytes | `a3d8f134ee58af6ad0fdf156cde161110727b62d234e42a40847c2874268265c` |
| `vbmeta_vendor_a` | 65,536 bytes | `783cb9556509eefbcc742337303457942f3a174514154a9f982ad90e39c6167b` |

头信息（只读前 4096 bytes）：

- `boot_a`：magic `ANDROID!`，`header_version=4`，`kernel_size=54,123,008`，`ramdisk_size=0`。
- `init_boot_a`：magic `ANDROID!`，`header_version=4`，`kernel_size=0`，`ramdisk_size=2,863,730`。
- `vendor_boot_a`：magic `VNDRBOOT`；`dtbo_a`：magic `0xd7b7ab1e`（标准 DT table magic）。
- 对照 Task03C：Thin LTO 的 `Image` 为 42,269,184 bytes；Task02/03 打包产物的 `init_boot.img` 只有 2,048 bytes，而真机 active `init_boot_a` 有约 2.86 MB ramdisk。巨大的打包差异（以及 Task02 已记录的 `vendorsetup.sh` 缺失）再次说明：**不能把现有打包产物视为可直接刷入的完整启动链**。

---

## 5. 真机与 Task03 产物的适用性结论

| 门槛 | 结果 | 说明 |
| --- | --- | --- |
| ADB 授权、只读 root | **通过** | 用户已连接；已存在 KernelSU root；只读审计未改 root |
| Bootloader 解锁 | **通过（据 `/proc/bootconfig` orange）** | getprop `green/locked=1` 与 bootconfig 冲突，推断被伪装；未做 fastboot 重启验证 |
| 源码/内核基线匹配 | **未通过/阻塞** | 真机 `g408877dae2c9`，公开 b_16 分支 f736；无公开 Android 17 分支；实际 Full LTO、Task03 Thin LTO，配置还差 PGO/SCHED_DDL 等项 |
| GPT/参考布局假设 | **未通过/需重新设计** | super 与 userdata 不相邻；磁盘无尾部空闲；userdata 已用约 224 GiB；metadata 独立且 80% 使用 |
| 真机启动链完整性 | **未通过/未知** | 真机 boot/init_boot/vendor_boot 与 Task03 打包产物明显不同（尤其 init_boot 2,048 B vs 实际约 2.86 MB ramdisk） |
| 备份/恢复演练 | **未建立** | 本次只读；未验证任何回滚方案，不能开始写机 |
| 目标内核运行 / inline crypto / FBE | **未验证** | 从未启动 Task03 Image；WSL 主机 lab 不支持 inline crypto |

### 推荐决定（本次审计的结论）

1. **不要在当前 Android 17 固件上刷入 Task02/Task03 的任何 boot/init_boot/vendor_boot/DTBO/vbmeta/super/vendor_dlkm 镜像。** 这不是“已证明不兼容”的结论，而是“没有匹配源码和同构建证据、启动链明显不同、风险不可接受”。后果可能是无法开机、root/init_boot 被覆盖、需要恢复模式或清数据。
2. **优先离线路线：获取匹配的 Android 17 内核源码（或确认实际 `g408877dae2c9` 对应的 OnePlus 发布源码）后，从头重建并保持默认 Full LTO；同时基于真实 GPT 重新设计 thin 布局。** 在没有匹配源码之前，继续在 f736 上增加 P16-0005 等功能不会消除基线不匹配问题。
3. **如要使用当前 Task03 方案**：只能考虑先做完整备份/回滚验证，并评估将设备降级到与公开 `b_16.0.0_ace_2_pro` 源码匹配的 Android 16 固件；这涉及数据迁移/回滚，需要用户明确授权，当前不做。
4. **若目标是尽快在手机上使用双 Android 而不是内核移植研究**：继续投入 dm-thin 多系统的性价比低；应另行评估 DSU/GSI、工作资料/多用户等非侵入方案。本项目当前定位仍是专用实验机上的研究。

---

## 6. 只读边界与未做事项

**已做（全部只读）：**

- `adb devices`、`getprop`（逐项读取并本地筛选）、`id`、`getenforce`、`uname`、`/proc/version`、`/proc/bootconfig`、`/proc/config.gz`。
- `/proc/mounts`、`/proc/partitions`、`/sys/block`/`/sys/class/block`、`/vendor/etc/fstab.qcom`、`df -k`。
- `/dev/block/by-name` symlink 映射；对 `sda` primary/backup GPT 与 active boot 链分区做只读 `dd`/`sha256sum`/头部解析。
- 公开 OnePlusOSS 仓库分支列表查询和本地 git 对象检查。
- 所有原始 dump/临时解析文件只写入**Windows 本机临时目录**；公开仓库只保存脱敏摘要和哈希。

**未做（有意保持）：**

- 未刷机、未 `fastboot flash`/`set_active`/`erase`/`format`、未修改 AVB/vbmeta、未重锁/解锁。
- 未重启到 fastboot 或 recovery；未重启设备。
- 未向 `/data`、`/data/local/tmp`、`/metadata` 或 GPT 写任何文件；未扩大/缩小分区、未格式化或挂载任何块设备。
- 未运行 Task03 目标内核/镜像，未验证真机 inline crypto/FBE、wrapped-key、dm-default-key 行为。
- 未读取个人照片/消息/应用数据；root 模块清单未公开枚举。

---

## 附录：Task 04 证据

- [设备属性、内核版本、root 状态与文件系统摘要](task-04-evidence/device-identity.txt)
- [sda GPT 脱敏分区表](task-04-evidence/sda-gpt-summary.txt)
- [实际内核配置（`/proc/config.gz` 原件）](task-04-evidence/device-gki-config.gz)
- [实际 GKI 配置 vs Task02 GKI 配置差异](task-04-evidence/config-delta-vs-task02-gki.txt)
- [active slot 启动链大小/哈希/头信息](task-04-evidence/boot-chain-active-slot.txt)
- [实际 vendor_dlkm 模块清单摘要](task-04-evidence/module-inventory-summary.txt)；[模块文件清单](task-04-evidence/vendor_dlkm-ko-list.txt)；[modules.load](task-04-evidence/modules.load.txt)
- Task04 以前的离线实验与构建证据见 [Task 03 报告](task-03-minimal-dmthin-bringup.md) 与 [task-03-evidence/](task-03-evidence/)。
