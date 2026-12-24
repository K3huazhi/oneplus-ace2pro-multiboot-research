# Task 05：匹配源码排查与真实 GPT 下的布局改造（进行中）

> 更新时间：2026-12-24 23:06（Asia/Shanghai）  
> 状态：**进行中（工作记录）**。本阶段仅离线分析/本机实验，**没有向手机写入任何内容**。  
> 前置：[Task 04 真机只读审计](task-04-device-readonly-audit.md)。

## 1. 当前目标

依据 Task 04 的两个阻塞，推进两条离线路线：

1. 查找与真机 Android 17 / `PJA110_17.0.2.301(CN01)` / 内核 `5.15.180-android13-8-o-01179-g408877dae2c9` 匹配的 OnePlus 公开内核源码。
2. 基于已采集的真实 GPT、加密/userdata 状态，研究参考 dm-thin 布局工具为什么不能直接套用、需要改什么，以及有哪些不丢失现有数据或必须重建数据的选择。

## 2. 目前已完成（截至 23:06）

### 2.1 公开源码可获取性

- 2026-12-24 查询 OnePlusOSS 的 `android_kernel_common_oneplus_sm8550`、`android_kernel_oneplus_sm8550`、`android_kernel_modules_and_devicetree_oneplus_sm8550` 公开分支（GitHub API）：
  - common：12 个分支，最新 Android16 系列为 `oneplus/sm8550_b_16.0.0_ace_2_pro` @ `f73647f94c84`。
  - device：19 个分支，`oneplus/sm8550_b_16.0.0_ace_2_pro` @ `30483bd53804`。
  - modules/devicetree：19 个分支，`oneplus/sm8550_b_16.0.0_ace_2_pro` @ `de57127e1001`。
  - **没有看到 `b_17` / Android 17 分支**。
- `kernel_manifest` 的 `oneplus/sm8550` 当前仍为 `9429a781afe6`；org 搜索 sm8550 仅找到上述三个 kernel/modules repo。
- 本地固定 common 仓库 `git cat-file -t 408877dae2c9` 报不存在；GitHub API 以短 SHA 查询 commit 返回 422。
- **初步结论：截至当前公开 GitHub 来源中，未找到与实际运行内核 `g408877dae2c9` 匹配的源码。** 仍需继续查 OnePlus 官方开源发布渠道/其他可核实镜像；不能把“GitHub 未见分支”绝对写成永久不存在。

### 2.2 参考布局工具的约束（精确到代码）

重新阅读固定参考仓库 `Android-Ultimate-MultiBoot` @ `ab54658…` 的关键实现：

- `docs/ARCHITECTURE.md`：参考样本是 Xiaomi 15（dada，SM8750），440 GiB pool + 1 GiB dm-thin metadata，A/B thin 卷各 440 GiB；B 使用独立 `metadata2` 64 MiB；A/B 各自 F2FS + FBE + metadata encryption；使用定制 TWRP/KernelSU 模块。**不是通用安装器，明确“不能直接刷机”“无损迁移、任意机型、完整安装流程”未覆盖。**
- `README.md`：OnePlus 设备目录是“待贡献”，没有已验证机型或刷机流程；“当前是源码研究版，不能直接刷机”。
- `storage/thin_a_layout.py::propose()`：
  - 接受的布局是“final userdata 被替换，可选扩张 super”。要求 `super` 的 end LBA + 1 == `userdata` start LBA 且 `userdata` 结束于 last usable LBA（第 269–270 行），否则抛 `only contiguous super then final userdata replacement is supported`。
  - 新角色：`multios_pool_data`（占用原 userdata GPT entry）、`multios_thin_meta`、可选 `multios_backup`、`metadata2`；从 `new_super_end + super_gap` 起在旧 userdata 范围内顺序分配。**原 userdata 数据不保留**；返回 `deployable=False`、`requires_data_recreation=True`，并列出 `lp_plan_required` 等阻断条件。
  - 需要至少 2 个（无本地 backup）或 3 个（有本地 backup）全零空 GPT entry；本机有 18 个空 entry，数量足够。
- 因此 Task04 看到的“相邻性失败”是**该工具的硬编码策略**，不是 UFS/内核实测证明无法重排。实际的布局改造可以有两个方向，见第 3 节。

### 2.3 F2FS 缩容可行性（初步，不含目标机操作）

这是“从 userdata 尾部腾出空间、同时保留现有数据”候选方案的关键技术点：

- 目标固定源码 `fs/f2fs/gc.c:2070` 的 `f2fs_resize_fs()` 接收 `block_count <= old_block_count`，检查 section 对齐和可用块/保留块，然后可对尾部 segment 做收缩；说明 **5.15.180 内核代码本身有离线收缩实现**（不是在线任意缩）。
- 真机实际 `/system/bin/fsck.f2fs` 大小为 370,904 bytes，`/system/bin/resize.f2fs -> fsck.f2fs`，版本输出 **`resize.f2fs 1.16.0 (2023-04-11)`**。只读 `ls/-V` 查询，未对 `/data` 运行 resize。
- WSL 主机 Ubuntu 22.04 自带工具较旧（1.14.0，man page 仍写只支持扩展），不能作为 1.16.0 行为的验证。
- 已获取 f2fs-tools **v1.16.0** 源码（`git clone --branch v1.16.0`；commit `06c027abc6153c4a97cba5317844e8dcaaee3cf7`）到 WSL `/home/builder/f2fs-tools-1.16.0`，并已安装构建所需 autoconf/automake/libtool/uuid-dev/libselinux1-dev 等依赖。**尚未完成 f2fs-tools 1.16 编译/普通文件缩容实验**；该实验不会接触真机。

## 3. 两条布局改造方向（仅分析，未选定，未写机）

### 方向 A：破坏性重建布局（可能保留 super 不变，避开相邻性限制）

真实 GPT 中 `super`（15 GiB）和 `userdata`（约 456.93 GiB）之间夹有 7 个分区；如果不扩展 `super`，dm-thin 的 pool/metadata 等新角色并不需要紧邻 super：可以在**旧 userdata 的起始 LBA 4,031,212** 开始，将原 userdata entry 替换为 `multios_pool_data`，再顺序放 `multios_thin_meta`、`multios_backup`（可选）、`metadata2`。这相当于把 `propose()` 的兼容条件改为“super_bytes 等于现有大小时允许 `us` 不紧邻 `se+1`，cursor 从 `us` 开始”。

- 数值上，旧 userdata 有 456.93 GiB；参考样本的 440 GiB pool + 1 GiB dm-thin metadata + 64 MiB metadata2 + 可选 backup + tail reserve 有可能在容量上放下（待精确计算）。
- **代价：原 userdata 整个被替换，现有 224 GiB 个人数据和当前 Android 17 系统不能保留；必须先从外部完整备份并重新安装/初始化。** 参考项目自己也没有无损迁移/完整安装闭环。
- `super` 保持 15 GiB 是否足以容纳双系统所需 dynamic partitions 尚未评估；不能假设能扩容（其后的 vbmeta/metadata 等不可擅动）。
- 因此这是**未来的可研究破坏性路线**，不适合在用户日常机未备份前直接执行。

### 方向 B：保留现有数据的尾部缩容（优先仅做离线可行性）

保留现有 `userdata` 开头和全部现有数据，从尾部缩小 F2FS，把释放的尾部空间新增为 pool/metadata/backup/metadata2 分区。这样不用移动 `super` 后面的 vbmeta/metadata 等，也不必把现有数据整体备份/重装（仍需完整备份作为安全网，且缩容是不可轻率执行的操作）。

需要验证/改造的点：

- 真机固件自带 f2fs-tools 1.16.0 是否支持安全的离线 shrink；需用同版本工具在**普通文件镜像**上复现（进行中）。
- 即使技术可行，`dm-thin` 参考架构假设 A 的 `/data` 也来自 thin 卷。保留当前 stock userdata 作为 A 后，A 不在共享池中，B 只能使用独立的静态池，**不是参考实现的双系统共享空闲空间**；要维持参考模型，A 仍需迁入 thin 卷。
- 或者需设计新流程（新建 B 专用池，A 保持 stock）——这已经超出原参考 `thin_a_layout`/启动 profile 的范围，需要另行代码和验证。
- 缩容需要离线（卸载）或在 Android 维护模式下进行；日常运行中的 `userdata` 无法直接在线调整分区。`/metadata` 已用 80%，不能动；`rawdump`/`splash_odm` 不能当空闲区。

目前**两个方向都没有执行任何真机变更**；A 是破坏性，B 的保留数据好处尚未验证。

## 4. 下一步（Task 05 剩余工作）

1. 继续查 OnePlus 官方开源发布网页/其他权威渠道是否提供 Android 17 对应源码或源码申请记录；记录可复现 URL/日期。
2. 在 WSL 构建 f2fs-tools 1.16.0，用 loop/普通文件做离线 shrink 实验（无数据、数据、低空间、失败场景；验证工具退出码/文件校验/FSCK）。不接触真机。
3. 用真实 GPT 脱敏数据做离线容量计算，穷举 A/B 两种方向所需分区边界（不生成可刷写 GPT、不写设备），评估 440 GiB pool 等参考参数与可用空间。
4. 汇总是否需要先等待 OnePlus 发布 Android17 源码、或用户选择备份/降级路线。

## 5. 安全边界

本次及随后 Task 05 工作只在 WSL/Windows 本机进行；手机仍连接但不执行写操作。不刷机、不解锁、不调用设备上的 `resize.f2fs`/`fsck.f2fs` 对 `/data` 做修改，不写 GPT，不重启。
