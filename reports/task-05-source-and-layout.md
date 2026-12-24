# Task 05：匹配源码排查与真实 GPT 下的布局改造

> 时间：2026-12-24 23:00–23:12（Asia/Shanghai）  
> 状态：**离线部分完成；仍未选定可部署方案，未向手机写入任何内容。**  
> 前置：[Task 04 真机只读审计](task-04-device-readonly-audit.md)。  
> 范围：公开源码可获取性；参考 dm-thin 布局实现与真实 GPT 的兼容性；F2FS 1.16 离线缩容的隔离主机可行性；容量算术。**不是可刷机方案，也不构成刷机授权。**

## 1. 结论摘要

1. **没有找到匹配 Android 17 真机的公开 OnePlusOSS 内核分支。** 在 2026-12-24 23:11:49 +08:00 复查：common/device/modules 三个 sm8550 仓库公开分支分别为 12/19/19 个，最新均为 `oneplus/sm8550_b_16.0.0_*` 系列，没有 `b_17`/Android 17 分支；`kernel_manifest` 的 `oneplus/sm8550` 仍为 `9429a781afe6`。因此目前无法按真机实际内核 `408877dae2c9` 做匹配的 Full LTO 重建。
2. **Task03 的固定参考 `thin_a_layout.py` 不能直接在真实 GPT 上运行。** 它硬编码要求 `super` 后紧邻最终 `userdata`，本机相差 90,340 个 4 KiB LBA（中间 7 个分区）；并且该布局返回 `deployable=False`、`requires_data_recreation=True`，参考项目文档也明确说“不能直接刷机、无损迁移/完整安装流程未覆盖”。本阶段没有修改或运行其写入流程。
3. **离线 F2FS 缩容在隔离主机上可行，但不是真机验证。** 用真机固件同版本（`f2fs-tools v1.16.0`，从官方源码 tag 构建）在 1 GiB 普通文件+loop+F2FS 上测试，400 MiB 随机数据分别在缩到 **768 MiB / 704 MiB / 512 MiB** 时：`resize_exit=0`、`fsck_exit=0`、重新截断文件并重挂后 marker/400 MiB payload 的 SHA-256 都一致。日志有 `Invalid CP CRC offset: 0` / `[FSCK] fixing SIT types` 告警但 rc=0、列出的完整性检查均为 `[Ok]`；不能把这当成零告警或无风险证明。
4. **真实 GPT 的容量算术显示两个方向代价差异很大：**
   - **破坏性重建（旧 userdata 整个不保留）**：若保持现有 15 GiB `super` 不变，可以只修改布局工具对 `se+1==us` 的限制，从旧 `userdata` 起点 `us=4,031,212` 开始排 pool/metadata2 等；440 GiB pool + 1 GiB dm-thin metadata + 64 MiB metadata2 + 1 GiB tail reserve（+ 可选 8 GiB 本地 backup 示例）在 456.93 GiB 旧 userdata 范围内数值上能放下。**代价是清空当前约 224 GiB 数据和当前 Android 17；super 15 GiB 是否足够双系统也未知。**
   - **保留现有数据的尾部缩容（方向 B）**：保留当前 F2FS 前缀并缩小尾部。保留 320 GiB 时，扣掉 1 GiB dm-thin metadata、64 MiB metadata2、1 GiB tail reserve 后，pool 最大约 **134.87 GiB**（无本地 backup）；保留 384 GiB 时 pool 仅约 **70.87 GiB**；不可能在保留有意义大小的现有数据的同时照搬参考的 440 GiB pool。并且这样当前 Android 的 `/data` 仍在 stock userdata 上，**不是**参考架构的“两套系统共享同一个 dm-thin 空闲池”，需要改架构/安装器。
5. **建议维持暂停真机写入。** 主要阻塞仍是匹配源码；布局改造只有破坏性重建路线能在容量上接近参考样本，但需要完整备份、恢复演练和独立设计验证。任何对 `/data` 或 GPT 的动作都不能在现阶段的日常机上执行。

## 2. 公开源码可获取性（可复查记录）

完整记录：[source-availability.txt](task-05-evidence/source-availability.txt)（GitHub REST API 查询时间见文件首行）。

| 仓库 | 公开分支数 | sm8550 最新/包含系列 | 是否有 17/b_17 | 备注 |
| --- | ---: | --- | --- | --- |
| [android_kernel_common_oneplus_sm8550](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550) | 12 | `oneplus/sm8550_b_16.0.0_ace_2_pro@f73647f94c84` | 否 | 与固定目标一致；`pushed_at=2026-10-30T10:49:04Z` |
| [android_kernel_oneplus_sm8550](https://github.com/OnePlusOSS/android_kernel_oneplus_sm8550) | 19 | `…b_16.0.0_ace_2_pro@30483bd53804` | 否 | `pushed_at=2026-10-30T10:37:01Z` |
| [android_kernel_modules_and_devicetree_oneplus_sm8550](https://github.com/OnePlusOSS/android_kernel_modules_and_devicetree_oneplus_sm8550) | 19 | `…b_16.0.0_ace_2_pro@de57127e1001` | 否 | `pushed_at=2026-10-30T10:37:42Z` |
| [kernel_manifest](https://github.com/OnePlusOSS/kernel_manifest) | 分支 `oneplus/sm8550` | `9429a781afe67f89689269575937bb457ca158d2` | — | 仓库整体 `pushed_at=2026-12-07T09:59:47Z`；sm8550 分支仍为旧提交 |

- 在固定公开 common 本地 git 对象中 `408877dae2c9` 不存在（`git cat-file -t` 失败）；GitHub API 查询短 SHA commit 返回 HTTP 422。未找到匹配公开分支/来源，不能据此证明 OnePlus 永远不会发布或没有内部源码；仍应关注官方开源渠道/工单反馈。
- 与真机 Task04 对照：实际 `5.15.180…g408877dae2c9`、Android 17、Full LTO；Task02/03 固定公开 f736 Android16、Task03 为 Thin LTO。**即使后续重新启用 Task03C，也仍是旧基线；必须先拿到匹配源码。**

## 3. 参考实现与真实 GPT 的精确冲突

参考仓库固定 `ab54658…`：

- `README.md` 开头：“当前是源码研究版，不能直接刷机。”只记录 Xiaomi 15 一个样本；OnePlus 设备目录是“待贡献”，没有已验证机型/安装包/通用刷机流程。
- `docs/ARCHITECTURE.md`：Xiaomi 15（dada，SM8750）的样本配置为 440 GiB 数据池 + 1 GiB dm-thin metadata、1 MiB chunk；A/B 各 440 GiB 逻辑卷；B 使用独立 64 MiB `metadata2`；A/B 各自 F2FS、FBE 与 metadata encryption。定制 TWRP 和 KernelSU WebUI 也是参考样本的一部分，不能直接假设 Ace 2 Pro 可用。
- `PORTING.md`：要求实际核对启动恢复、分区/OTA、内核/KMI、存储、凭据和容量；特别指出“不能只按处理器或品牌判断兼容性”，也不能照抄其他设备的偏移/身份/几何。
- `storage/thin_a_layout.py::propose()`：
  - 第 269–270 行要求 `super` end + 1 == `userdata` start 且 `userdata` end == last usable LBA，否则拒绝；Task04 真机 `se+1=3,940,872`、`us=4,031,212`，相差 90,340 个 LBA（约 352.9 MiB）。
  - 支持的角色只有 `multios_pool_data`、`multios_thin_meta`、可选 `multios_backup`、`metadata2`；从 cursor 起顺序分配，占用原 userdata entry/范围内空间。
  - 返回 `deployable=False`、`requires_data_recreation=True`、`lp_plan_required=True`，阻断含容量审批、恢复/备份、FBE/生产激活验收、单独刷机授权等；不能把“布局算术可行”当作可部署。
  - 实际 GPT 有 18 个全零空 entry，工具需要的最少 2/3 个空 entry 足够；空 entry 不是当前问题，空间/分区语义和源数据才是。
- 参考实测记录 `docs/VERIFICATION.md` 还记录了多次失败（无法启动、锁屏密码失败、数据环境重建等）；结论只适用于**后续适配状态**，不承诺已有双系统无损迁移。

**真实 GPT 的相关事实（来自 Task04）：**

```text
super              LBA    8,712 ..   3,940,871   (15 GiB)
metadata           LBA 3,940,936 ..  3,957,319   (64 MiB, F2FS, 80% used, encryption key directory)
rawdump            LBA 3,957,320 ..  4,022,855   (256 MiB)
splash_odm         LBA 4,022,856 ..  4,031,211   (34,226,176 bytes)
userdata           LBA 4,031,212 ..123,812,858   (456.9307 GiB; ~223.6 GiB used; ~233.3 GiB available)
```

- 全盘 14 个分区从 LBA 6 到 LBA 123,812,858 连续铺满，**无尾部空闲**；`super` 与 `userdata` 之间有 `vbmeta_system_a/b`、`vbmeta_vendor_a/b`、`metadata`、`rawdump`、`splash_odm` 七块。
- 现有 `/data` 使用 `/dev/block/dm-17` → `sda14`，F2FS inlinecrypt；`/metadata` 独立且已用 80%，是加密元数据/密钥目录的一部分。**不能覆盖或移动 metadata/rawdump/splash_odm 来给 thin 腾地方。**

## 4. 两条布局改造方向（仅离线算术/设计）

计算脚本：[scripts/task-05-layout-calc.py](../scripts/task-05-layout-calc.py)（只读 Task04 脱敏 GPT 表，不生成可写 GPT/不操作手机）；输出：[layout-scenarios.txt](task-05-evidence/layout-scenarios.txt)。全程使用 4096-byte LBA；Scenarios 为算术提案，**不是部署计划**。

### 方向 A：破坏性重建（保持 super 不变，重排旧 userdata 范围）

**关键观察：** dm-thin 的 pool/metadata 分区并不天然需要紧邻 `super`；参考代码要求相邻，是因为它允许将 `super` 向后扩张到旧 userdata 的第一段。如果**不扩张 super**，可以直接以旧 `userdata` 起点 `us=4,031,212` 为 cursor，替换原 userdata entry 为 pool_data，再在旧 userdata 范围内放 metadata2 等角色；无需移动七个小分区。

数值示例（外部 backup=0，pool=440 GiB、thin_meta=1 GiB、metadata2=64 MiB、tail reserve=1 GiB）：

| 角色 | LBA | 大小 |
| --- | --- | --- |
| `multios_pool_data` | 4,031,212 .. 119,374,571 | 472,446,402,560 B（440 GiB） |
| `multios_thin_meta` | 119,374,572 .. 119,636,715 | 1 GiB |
| `metadata2` | 119,636,716 .. 119,653,099 | 64 MiB |
| `unused_tail_reserve`（保留） | 119,653,100 .. 119,915,243 | 1 GiB |
| **未分配余量** | 119,915,244 .. 123,812,858 | **15,964,631,040 B（14.8682 GiB）** |

总计角色 442.0625 GiB，在 456.9307 GiB 旧 userdata 范围内**数值上可放下**。若把 `multios_backup` 示例设为 8 GiB，总角色 450.0625 GiB，仍有 6.8682 GiB 未用；**8 GiB 只是布局示例，远不是现有 224 GiB 数据的完整备份**。

必须同时承认的限制：

- **该方案需要清除/重建整个 userdata，现有 Android 17 的 224 GiB 数据和系统不能保留。** 参考项目没有完整的无损迁移/自动安装流程；实际设备 `metadata`/密钥隔离、Android user 0 的 GateKeeper/锁屏凭据等仍需按参考的凭据策略独立适配（参考文档显示这些路径曾在 Xiaomi 15 上失败过多次）。
- `super` 保持 15 GiB 时，是否足够容纳两套系统的 dynamic partitions 尚未评估；若不扩张 super，参考里的 `super_bytes` 只能等于现有大小；要扩张必须移动紧邻其后的 vbmeta 等分区，风险/工作量大。
- pool data 起点在 `us` 仅按参考的 4 KiB 对齐；若安装器要求 1 MiB 对齐，起点前需最多 20 LBA padding（代价可忽略）。`thin_meta` 1 GiB 是否合适应结合 chunk 数、元数据备份策略再评审，不能仅因数值放得下就定稿。

### 方向 B：保留现有数据，从 userdata 尾部缩容（主机实验支持可行性，但架构不完整）

若先离线把现有 F2FS 从 456.93 GiB 缩到较小目标，再把尾部空间新建为分区，可避免整体清空现有 userdata。脚本计算（无本地 backup、thin_meta=1 GiB、metadata2=64 MiB、tail reserve=1 GiB；按 1 MiB 对齐 pool 起点）：

| 保留 userdata | 保留后已用比例（按当前约 223.63 GiB 已用估算） | 缩掉比例（相对 456.93 GiB） | 扣除元数据/保留后的最大 pool（无本地 backup） |
| ---: | ---: | ---: | ---: |
| 300 GiB | 74.54% | 34.34% | 154.8672 GiB |
| 320 GiB | 69.88% | 29.97% | **134.8672 GiB** |
| 384 GiB | 58.24% | 15.96% | 70.8672 GiB |
| 400 GiB | 55.91% | 12.46% | 54.8672 GiB |
| 440 GiB | 50.83% | 3.71% | 14.8672 GiB |

例：保留 320 GiB 时，`userdata` 新 end LBA = 87,917,291；从 87,917,312（留 20 LBA 做 1 MiB 对齐）起，最大 `multios_pool_data` 为 144,812,539,904 B（134.8672 GiB），之后是 thin_meta 1 GiB（LBA 123,271,936..123,534,079）、metadata2 64 MiB（123,534,080..123,550,463）、tail reserve 1 GiB（123,550,464..123,812,607）。有 8 GiB 本地 backup 时 pool 再少 8 GiB。

**关键限制：**

- 这是把当前 userdata **保留为 stock F2FS 前缀**。若保留它作为系统 A 的 `/data`，A 不在 dm-thin 池里；B 的池只能独立使用，**不是参考项目的共享空闲空间架构**。若要实现参考模型，A 的数据也必须迁入 thin 卷，尾部缩容并不能自动解决，仍需要迁移/重建与全新启动 profile。
- 即使只做“A 保持 stock、新建一个独立 B 池”，也需要修改参考的 `thin_a_layout`、启动 profile、fstab/init、容量反馈、备份和恢复路径；本阶段只做了算术，没有写任何实现。
- 参考样本 440 GiB pool 只有方向 A（清空旧数据）在容量上可行；保留现有数据的方案最多约 135 GiB pool（保留 320 GiB 时）且非共享模型。
- `rawdump`/`splash_odm` 不可复用；`metadata` 不可覆盖；不改动现有 GPT 的前提下，尾部缩容是唯一不丢失现有 userdata 的物理腾挪方向，但如上所述，它不足以直接落地参考架构。

## 5. F2FS 离线缩容主机实验（已完成，非真机）

动机：真机 `/system/bin/resize.f2fs -> fsck.f2fs`，`resize.f2fs -V` 为 **1.16.0 (2023-04-11)**；WSL Ubuntu 自带的 1.14 手册仍称只支持扩展，因此需要验证同版本 1.16 的实际行为。工具来源与限制见 [f2fs-tools-1.16-provenance.txt](task-05-evidence/f2fs-tools-1.16-provenance.txt)。

- **工具来源**：从 `https://git.kernel.org/pub/scm/linux/kernel/git/jaegeuk/f2fs-tools.git` 取 `v1.16.0`，commit `06c027abc6153c4a97cba5317844e8dcaaee3cf7`；在 WSL 构建/安装。源码 `fsck/resize.c:685` 有 `f2fs_resize_shrink()`；`f2fs_resize()` 要求 shrink 时传入 `-s`（safe resize）。脚本：[scripts/task-05-f2fs-shrink-lab.sh](../scripts/task-05-f2fs-shrink-lab.sh)。
- **隔离环境**：WSL2 主机内核 `6.18.33.2-microsoft-standard-WSL2`；只使用普通文件 `/home/builder/f2fs-shrink-lab-*` 与专用 loop；**没有触碰手机 `/data`，没有调用手机 resize.f2fs**。
- **流程**：1 GiB 文件 → `mkfs.f2fs -f`（1.16）→ 挂载、写 marker 与 400 MiB `/dev/urandom` payload、`sync`、记录 SHA-256、卸载 → `resize.f2fs -s -t <target_sectors>` → 分离 loop、把 backing 文件 truncate 到目标大小再挂载 → `fsck.f2fs -f`（记录退出码）→ 重挂并比较 marker/payload SHA-256。

| 目标大小 | 缩容比例 | `resize_exit` | `fsck_exit` | 重挂后结果 |
| ---: | ---: | ---: | ---: | --- |
| 768 MiB | 25% | 0 | 0 | marker+400 MiB payload SHA-256 before==after；df 约 61% used |
| 704 MiB | 31.25% | 0 | 0 | before==after；df 约 67% used |
| 512 MiB（紧） | 50% | 0 | 0 | before==after；df 约 92% used；**仅作边界观察，不推荐在实际数据上压缩到这种用量** |

日志：[768 MiB](task-05-evidence/f2fs-shrink-1024-to-768.log)、[704 MiB](task-05-evidence/f2fs-shrink-1024-to-704.log)、[512 MiB tight](task-05-evidence/f2fs-shrink-1024-to-512-tight.log)。

**警告与边界：**

- 三次 fsck 输出均含 `Invalid CP CRC offset: 0` 和 `[FSCK] fixing SIT types`，虽然 rc=0 且列出的完整性检查为 `[Ok]`；这是需要额外审查的告警，不能称为“干净无告警”。`resize.log` 还显示它移动了 current segment、`Try to do defragement: Done`。
- 只测了 WSL 6.18 主机 + 1.16 工具对普通文件/loop 的少量样本；**不是手机内核 5.15.180 g408877、不是实际 224 GiB 文件系统、不是加密 FBE/metadata encryption、不是掉电/中断/高碎片/满盘**。真机 `/data` 使用 inlinecrypt，而测试镜像 `encrypt level = 0`，加密状态差异尚未验证。
- 真实设备上执行缩容还需要：完整备份、进入维护/离线状态、确认 stock Android 17 的 f2fs 工具/内核行为、分区表与 fstab/启动的原子恢复；本阶段全部未做。

## 6. 结论与下一步

### 当前决策

- **不向手机写入。** 未改 GPT、未 resize `/data`、未调用设备 fsck/resize、未刷机、未重启；所有实验在 WSL 普通文件/loop 上。
- **源码缺口优先**：目前无匹配 Android17/`g408877dae2c9` 的公开 `b_17` 分支；继续以 OnePlus 官方 OSS 发布渠道为准。没有匹配源码时，继续打磨 f736 的补丁/布局不能产生可验证真机方案。
- **布局研究可以继续离线做**，但当前两条路都未满足部署门槛：
  - 方向 A 是可行的**破坏性重建算术候选**（需要清空 224 GiB 数据、重新安装双系统、解决 super 15 GiB 容量、凭据隔离/安装器/恢复验证）；绝不能直接写机。
  - 方向 B 的主机 F2FS shrink 实验通过，但它是**独立静态池/架构改造**的前提，不是参考共享池的即用方案；实际数据上仍高风险。

### 建议的下一步（需用户选择/授权）

1. **等/查 OnePlus Android17 源码**：关注 OnePlusOSS 或提交源码请求；取得与真机固件/内核 commit 匹配的源码后再走 Full LTO 重建和 KMI/模块/DTB 对照。
2. **探索实验机/旧数据备份后的破坏性路线**：如果用户愿意把该机作为实验机并完整备份，我可以继续离线起草针对本机真实 GPT 的布局提案、安装器改造清单与回滚/恢复验收方案，仍然先不写机；此路线要接受最终需重建 Android17。
3. **保留日常数据的折中路线**：若用户不愿清空数据，则需重设计“stock A 保持 + 独立 B 池”的非共享架构，或考虑 DSU/GSI/工作资料等不改 dm-thin/内核的替代；不能照搬参考共享池验收。
4. **不进入写机阶段，直到**：匹配源码、完整备份与恢复演练、真实 GPT 布局提案获得独立复核、以及用户单独明确刷机授权。

## 7. 证据索引

- 源码可获取性：[source-availability.txt](task-05-evidence/source-availability.txt)
- 布局容量算术：[layout-scenarios.txt](task-05-evidence/layout-scenarios.txt)；计算脚本：[task-05-layout-calc.py](../scripts/task-05-layout-calc.py)
- F2FS 工具来源/主机环境：[f2fs-tools-1.16-provenance.txt](task-05-evidence/f2fs-tools-1.16-provenance.txt)
- F2FS 缩容日志：[768 MiB](task-05-evidence/f2fs-shrink-1024-to-768.log)、[704 MiB](task-05-evidence/f2fs-shrink-1024-to-704.log)、[512 MiB tight](task-05-evidence/f2fs-shrink-1024-to-512-tight.log)
- 实验脚本：[task-05-f2fs-shrink-lab.sh](../scripts/task-05-f2fs-shrink-lab.sh)
- 前置真机证据：[Task 04 报告](task-04-device-readonly-audit.md)、[task-04-evidence/](task-04-evidence/)
- 证据校验：[task-05-evidence/SHA256SUMS](task-05-evidence/SHA256SUMS)
