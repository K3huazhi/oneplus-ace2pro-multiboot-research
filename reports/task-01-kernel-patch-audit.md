# Task 01：Android-Ultimate-MultiBoot 内核补丁兼容性初步审计

> 研究记录与进度仓库：<https://github.com/K3huazhi/oneplus-ace2pro-multiboot-research>  
> 设备：OnePlus Ace 2 Pro（PJA110 / `xigua`）  
> 目标内核：Linux 5.15.180，OnePlusOSS `android_kernel_common_oneplus_sm8550`，分支 `oneplus/sm8550_b_16.0.0_ace_2_pro`  
> 审计日期：2026-12-23  
> 审计性质：**仅静态源码对照**。未修改任何参考或目标仓库文件，未编译内核，未连接、读取或操作真机，未触碰 GPT / userdata。

## 结论速览

1. 参考项目共 **11 个内核补丁**：`kernel/patches/` 下有 8 个，`devices/xiaomi/dada/kernel/` 下有 3 个设备专属补丁；[`device.json`](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/devices/xiaomi/dada/device.json) 给出了完整顺序和 SHA-256，本文已逐个核对。
2. 参考项目把其中 **8 个列为双安卓基线、3 个列为容量保护实验**。这是小米 15 参考实现的划分，不能直接等同于 OnePlus 首个原型的必需清单。
3. 对 OnePlus 5.15.180 的静态迁移分类（按技术迁移动作划分，另列阶段优先级）：

| 分类 | 补丁 | 含义 |
| --- | --- | --- |
| A | P2-0001、P16-0002、P16-0004 | 理论可回移，结构和依赖基本对应，仅需少量适配；**不代表已编译或运行验证** |
| B | P16-0005 | 需要根据 5.15.180 的 F2FS 和 DM 内部结构修改，但设计无需推翻 |
| C | P16-0006、P16-0007、P16-0008 | 若未来回到容量保护课题，需要重新设计/重写，不能直接搬 |
| D | P1-0001、P10-0002、P16-0001、P16-0003 | OnePlus 第一阶段原型不应携带；参考 ROM 兼容代码或非功能性标记 |

4. **严格到“能把两套未加密 F2FS 放到 dm-thin 上读写”的最小内核动作，只是开启 `CONFIG_DM_THIN_PROVISIONING`，并不需要任何参考补丁。** 5.15.180 已有 dm-thin 实现；公开配置未启用它。
5. 若要验证目标 Android 正常的 FBE / wrapped-key 数据路径，**最低必需补丁是 P2-0001（dm-thin 内联加密透传标志）**。P16-0002 不是首次挂载的编译前提，但应在任何容量压力或长期写入实验之前加入，修复/强化 metadata 接近耗尽时的提交路径。
6. **P16-0005 属于容量反馈，不是首次点亮的前提，但应是第一阶段后半段的重点审计/适配项**；否则 F2FS 和应用会继续按逻辑卷大小报告可用空间。它只报告余量，不保护空间，不应当作写入准入。
7. **P16-0006 / P16-0007 / P16-0008 都是容量保护实验，第一阶段不启用。** 参考项目自身也明确说明这些功能未完成整机/整核验证，不能把它们计入“双系统基础功能”。
8. 本次所有兼容性判断均未经过编译、链接、模块加载或真机验证。

---

## 1. 研究环境、固定版本与方法

### 1.1 固定版本

| 对象 | 仓库 / 分支 | 审计使用提交 | 提交时间 / 说明 |
| --- | --- | --- | --- |
| 参考框架 | `Blue-ISE/Android-Ultimate-MultiBoot`，`main` | `ab54658943cc2153807545f6e788fd965a045b94` | 2026-12-19，`Initial release` |
| 参考实现源项目 | `Blue-ISE/Xiaomi15-MultiOS`，`main` | `7851c7398247550e952bc250b914abd60b83215f` | 2026-12-19；框架中的 3 个设备补丁副本与其对应补丁一致 |
| 目标公共内核 | `OnePlusOSS/android_kernel_common_oneplus_sm8550`，`oneplus/sm8550_b_16.0.0_ace_2_pro` | `f73647f94c84f5eabcaa00500594e152a29a4d38` | `Synchronize code for OnePlus PJA110_16.0.3.500(CN01)`；基于 QCOM `android13-5.15-2025-05_r6` |
| 目标设备内核配置（辅助） | `OnePlusOSS/android_kernel_oneplus_sm8550`，`oneplus/sm8550_b_16.0.0_ace_2_pro` | `30483bd5380464b2fcdec9d5002ba4e4086620a0` | 2026-12-25，`PJA110_16.0.2.400(CN01)` 同步提交；仅用于读取 `arch/arm64/configs/vendor/` 片段 |

目标公共内核的 [`Makefile:1-5`](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/Makefile#L1-L5) 为 `VERSION=5`、`PATCHLEVEL=15`、`SUBLEVEL=180`。该源码是 OnePlus/QCOM Android13-5.15 树，不是纯主线 5.15.180；因此本文结论只对这份固定源码成立。

配置辅助提交与公共内核对并非同一发布号。报告只把实际读取到的配置片段作为旁证；最终应以实际构建产物的最终 `.config` 为准。

### 1.2 阅读范围与方法

已读取：

- 参考：`kernel/patches/` 全部 8 个文件；`devices/xiaomi/dada/kernel/` 的 3 个补丁；`README.md`、`PORTING.md`、`docs/ARCHITECTURE.md`、`docs/VERIFICATION.md`、`docs/storage-protection.md`、`devices/xiaomi/dada/device.json`。
- 目标：`drivers/md/dm-thin.c`、`dm-thin-metadata.c`、`dm-thin-metadata.h`、`persistent-data/dm-transaction-manager.c`、`dm-table.c`、`dm.c`、`dm-core.h`、`dm.h`、`Kconfig`、`Makefile`、`include/linux/device-mapper.h`；`fs/f2fs/` 的相关文件；`arch/arm64/configs/gki_defconfig` 及辅助设备树中的 vendor 配置片段。
- 方法：逐 hunk 阅读补丁涉及的旧函数与新代码，再在目标源码中定位对应函数、结构体字段、调用方和锁/错误路径，对照 Kconfig 依赖与配置。对通用补丁另做 **只读的 `git apply --check`**；该辅助检查不写入文件，也不代表可编译。
- 行号均针对上述固定 Git 提交；链接指向对应提交的具体文件。

### 1.3 关于 A 类结论的边界

A 类仅表示：**静态阅读表明算法、数据结构和调用的接口在目标树中存在，未发现需要重新设计的高层差异，补丁的差异主要是少量上下文或参数适配。** 本次没有编译，因此无法排除以下问题：头文件/函数原型细节、编译器告警、LTO/CFI/符号导出、KMI/CRC、模块加载及运行时锁语义问题。

---

## 2. 参考项目全部内核补丁清单

`kernel/patches/` 只有 8 个；另外 3 个由设备清单从 `devices/xiaomi/dada/kernel/` 引入。下表顺序与 [`device.json`](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/devices/xiaomi/dada/device.json#L12-L57) 一致，SHA-256 已逐一重算并匹配清单。

| # | 相对参考库的路径 | 参考归类 | SHA-256（前 16 位） |
| --- | --- | --- | --- |
| 1 | `devices/xiaomi/dada/kernel/P1-0001-required-vendor-interfaces.patch` | 基线（参考 ROM 兼容） | `6cd9bca67c3c1c17` |
| 2 | `kernel/patches/P2-0001-dm-thin-inline-crypto.patch` | 基线（加密能力） | `ec7c88459ef12600` |
| 3 | `devices/xiaomi/dada/kernel/P10-0002-os4-412-interfaces-complete.patch` | 基线（参考 ROM 兼容） | `2b7f1dd90f600f76` |
| 4 | `devices/xiaomi/dada/kernel/P16-0001-selinux-netlink-complete.patch` | 基线（参考 ROM 兼容） | `3bc438f1109bdf91` |
| 5 | `kernel/patches/P16-0002-thin-metadata-checkpoint.patch` | 基线（metadata 可靠性） | `e994c50eadc05ed3` |
| 6 | `kernel/patches/P16-0003-thin-capacity-marker.patch` | 基线（版本标记） | `0d3577fec34c8839` |
| 7 | `kernel/patches/P16-0004-thin-metadata-reserve-32m.patch` | 基线（容量预留） | `6d699910216e0637` |
| 8 | `kernel/patches/P16-0005-shared-pool-statfs.patch` | 基线（共享容量反馈） | `ece726a171196fb3` |
| 9 | `kernel/patches/P16-0006-thin-backing-lease.patch` | **实验（容量保护）** | `5b18152d1817c8dd` |
| 10 | `kernel/patches/P16-0007-f2fs-backing-envelope.patch` | **实验（容量保护）** | `58114686fd0355d7` |
| 11 | `kernel/patches/P16-0008-f2fs-single-section-growth.patch` | **实验（容量保护）** | `92148c57cff96d0c` |

完整 SHA-256 可从上述固定 `device.json` 和补丁文件复算。参考资料：[README 的 8+3 说明](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/README.md#L68)、[内核补丁阅读顺序说明](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/kernel/README.md)。

### 2.1 参考项目给出的依赖/顺序

- `P1 → P10`：P10 在 P1 已修改的 vendor hook 导出文件继续追加接口；hunk 上下文建立在 P1 之后的状态上。
- `P16-0003 → P16-0004`：P16-0004 把 P16-0003 添加的 `MODULE_VERSION("1.24.0-multios-cp2")` 字符串改为 `...cp3`；直接单独套用第二段会失配。
- `P16-0005 → P16-0006`：P16-0006 使用 P16-0005 新增的 `dm_thin_capacity`、`CAPACITY_MAX_DEPTH`、`capacity_child_device` 等符号。
- `P16-0002 → P16-0006`：P16-0006 调用 P16-0002 新增的 `ensure_metadata_space_for_mapping()`。
- `P16-0006 → P16-0007 → P16-0008`：P16-0007 调用 `dm_thin_backing_prepare_pin/query/release`；P16-0008 直接修改 P16-0007 新建的 `fs/f2fs/backing-envelope.c` 并依赖其类型/接口。
- P2、P16-0001 与存储补丁之间没有同文件文本依赖；P16-0002/0005 的实现独立性见下文。

---

## 3. 各补丁功能摘要

### 3.1 双系统基础与直接数据能力

#### P2-0001：`dm-thin` 内联加密透传（4 添加 / 3 删除）

文件：`drivers/md/dm-thin.c`。补丁来源头注明上游提交 `55a0fbd2ac3fe8f61a30ea697b2eb3034f6778c8`，标题 `dm: set DM_TARGET_PASSES_CRYPTO feature for dm-thin`。

- `pool_target`：在 `.features` 增加 `DM_TARGET_PASSES_CRYPTO`，`.version` 从 `{1,23,0}` 改为 `{1,24,0}`。
- `thin_target`：新增 `.features = DM_TARGET_PASSES_CRYPTO`，`.version` 从 `{1,23,0}` 改为 `{1,24,0}`。
- 位置：参考补丁 [`P2-0001` 第 19-35 行](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/kernel/patches/P2-0001-dm-thin-inline-crypto.patch#L19-L35)。

作用：dm-thin 的队列/表能力协商不再截断底层设备的 inline crypto 能力，使 FBE（含 wrapped key）能够沿 dm-thin 链路使用。它不实现密钥管理，也不新增加密算法。

#### P16-0002：`dm-thin` metadata 提交前检查与 transaction-manager 错误处理（约 230 行变更）

文件：`drivers/md/dm-thin.c` 与 `drivers/md/persistent-data/dm-transaction-manager.c`。

**dm-thin 部分：**

- 新增前置声明与实现 `ensure_metadata_space_for_mapping(struct pool *pool)`。它查询 metadata 空闲块；为零时先尝试 `commit(pool)`，提交后仍无空闲则返回 `-ENOSPC`；池已处于 out-of-metadata/更严重状态时返回 `-EINVAL`。参考补丁 [`P16-0002` 第 40-80 行](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/kernel/patches/P16-0002-thin-metadata-checkpoint.patch#L40-L80)。
- 在 `process_prepared_mapping()` 调用 `dm_thin_insert_block()` 之前调用该 helper；失败则标记 cell 错误并走原有清理路径。
- 在 `process_prepared_discard_no_passdown()` 调用 `dm_thin_remove_range()` 之前调用同一 helper；失败则 `bio_io_error`。注意：补丁改的是 **no-passdown** 丢弃路径，不是 passdown 的两阶段丢弃路径。

**transaction-manager 部分：**

- 给 `struct dm_transaction_manager` 增加 `shadow_error` 粘性错误。
- 重写 `insert_shadow()`：从“在 `void` 函数内 `kmalloc(GFP_NOIO)`，失败就静默不登记 shadow”改为“调用者先分配 `struct shadow_info`，注册函数不再失败”。
- `dm_tm_new_block()` 与 `dm_tm_shadow_block()` 在修改 metadata/space map 之前先 `kmalloc`，失败返回 `-ENOMEM` 并设置 `shadow_error`；`__shadow_block()` 失败时释放预留的 `shadow_info`。
- `dm_tm_pre_commit()` 在提交 space map 之前检查 `shadow_error`，避免 shadow 登记丢失后继续提交。（目标函数名是 `dm_tm_pre_commit`，对应参考补丁 [`P16-0002` 第 127-144 行](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/kernel/patches/P16-0002-thin-metadata-checkpoint.patch#L127-L144)。）

作用：让 metadata 低水位下已准备好的映射/丢弃可以安全失败或先 checkpoint，避免静默丢失 shadow 跟踪后继续提交。它不增加数据空间，也不改变 dm-thin 的总体 overprovision 策略。

### 3.2 容量反馈、标记与预留

#### P16-0003：容量功能版本标记（1 行）

在 `drivers/md/dm-thin.c` 的 `MODULE_LICENSE` 后增加 `MODULE_VERSION("1.24.0-multios-cp2")`。参考 [`P16-0003`](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/kernel/patches/P16-0003-thin-capacity-marker.patch#L3-L7)。

这不是 dm-thin 的 `target_type.version`（那个版本在 P2 后是 1.24.0），而是内核模块的版本元数据。参考用户态 `storage/native/production_activation.h` 的 `MULTIOS_CAPACITY_KERNEL_VERSION` 为 `"1.24.0-multios-cp3"`（应用 P16-0004 后的值），并注释说明固定入口读取 builtin `dm_thin_pool` 的 `MODULE_VERSION` 来拒绝旧容量内核。因此它是**工具链识别补丁状态的哨兵**，不是实际容量算法。若 OnePlus 新栈使用它，应重新定义自己的版本串并同步工具，不应原样声称自己的 dm-thin 是 1.24。

#### P16-0004：dm-thin internal metadata reserve 16 MiB → 32 MiB（2 行代码 + 标记变化）

- `drivers/md/dm-thin-metadata.c` 的 `__set_metadata_reserve()`：`max_blocks` 从 `4096`（16 MiB）改为 `8192`（32 MiB），注释写明是“full 440GiB single-A at 1MiB chunks”。参考 [`P16-0004` 第 3-11 行](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/kernel/patches/P16-0004-thin-metadata-reserve-32m.patch#L3-L11)。
- 把 P16-0003 的模块标记更新为 `1.24.0-multios-cp3`。

作用：提高 dm-thin metadata/checkpoint 的内部保留上限，以适配参考设备的池规模与 1 MiB chunk。**8192 这个值是为 440 GiB 物理池、单 A thin 映射服务的容量策略，不是 OnePlus 的推荐值。** 新设备需按池大小、chunk 大小、单/双 thin 映射数、最坏 metadata 树节点和 checkpoint 预留重新预算。

#### P16-0005：共享池余量查询与 F2FS `statfs` 容量反馈（约 500 行新增）

文件：新建 `include/linux/dm-thin-capacity.h`；修改 `drivers/md/dm-thin-metadata.{h,c}`、`drivers/md/dm-thin.c`、`fs/f2fs/{f2fs.h,debug.c,super.c,sysfs.c}`。

- 定义只读快照类型 `struct dm_thin_capacity`、状态 `NOT_THIN / HEALTHY / UNAVAILABLE`。
- 新增 `dm_pool_get_capacity(pmd, out)`：在 `pmd->root_lock` 下从 `data_sm`、`metadata_sm` 读取总量/空闲量，扣除 `pmd->metadata_reserve` 后填入快照；`fail_io` 或 `THIN_METADATA_NEEDS_CHECK_FLAG` 转为错误/不可用。参考 [`P16-0005` 第 80-124 行](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/kernel/patches/P16-0005-shared-pool-statfs.patch#L80-L124)。
- 新增 `capacity_from_bdev()` / `dm_thin_get_capacity()`：以 `dm_get_md()`/`dm_get_live_table()` 获取 DM 对象，解析最深层 thin target，同时只允许 `linear` 或 `default-key` 的等长恒等包装（最多 4 层）；检查表单一 target、非 suspended、pool 模式为 `PM_WRITE`、非 origin、逻辑大小一致，然后读取 pool 容量并填 `chunk_sectors`、设备号等。它导出 `EXPORT_SYMBOL_GPL(dm_thin_get_capacity)`。参考 [`P16-0005` 第 143-292 行](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/kernel/patches/P16-0005-shared-pool-statfs.patch#L143-L292)。
- F2FS 新增 `f2fs_get_shared_capacity()`：用 `current_reserved_blocks` 与 root reserve 计算 `free_budget_blocks/available_budget_blocks`；首次识别为 thin 后置 `SBI_SHARED_POOL_CAPACITY` 粘性标志，随后表替换/不可用也不会回退到巨大的逻辑空闲量。参考 [`P16-0005` 第 349-388 行](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/kernel/patches/P16-0005-shared-pool-statfs.patch#L349-L388)。
- `f2fs_statfs()` 在原有计算/项目配额之后，用 `min()` 把 `f_bfree/f_bavail/f_ffree` 压到共享池预算；`f2fs_fill_super()` 设置识别标志；`debug.c` 增加 SBI 标志名；`sysfs.c` 增加只读 `shared_pool_capacity`，输出状态、余量、设备号、交易号、预算，末尾明确 `enforcement=none`。参考 [`P16-0005` 第 390-486 行](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/kernel/patches/P16-0005-shared-pool-statfs.patch#L390-L486)。

注意：补丁自己的头注释写明 `Reporting snapshot only: no reservation, write admission or GC guarantee`。它能改善 F2FS/上层对可用空间的认知，**不是写满保护**。

### 3.3 容量保护实验（不属于第一阶段基础功能）

#### P16-0006：dm-thin 物理 backing lease（约 680 行新增）

文件：`drivers/md/dm-thin.c`、`dm-thin-metadata.{h,c}`、新建 `drivers/md/dm-thin-backing.c`（以 `#include "dm-thin-backing.c"` 编入 `dm-thin.o`）、新建 `include/linux/dm-thin-backing.h`。

- 新增 `dm_pool_alloc_backing_blocks()`：在一次 root-lock 临界区内按需批量预分配物理数据块，并区分“预算不足的干净失败”与可能已改事务根的 metadata 错误。参考 [`P16-0006` 第 138-176 行](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/kernel/patches/P16-0006-thin-backing-lease.patch#L138-L176)。
- 新增三个对外 API：`dm_thin_backing_prepare_pin()`、`dm_thin_backing_query()`、`dm_thin_backing_release()`。它们按 thin 设备的虚拟块维护 RB 树 `backing_chunks`，在 pool 上加 `backing_mutex`、`backing_commit_lock`、`backing_pins`，通过预分配、`dm_kcopyd_zero`、`dm_thin_insert_block`、`commit` 等流程把指定范围变成“已真实映射并固定”的 chunks。参考补丁 [`P16-0006` 第 674-798 行](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/kernel/patches/P16-0006-thin-backing-lease.patch#L674-L798)。
- 修改 `process_discard_bio()`：范围被 pin 时直接结束 discard，避免回收固定物理块；`process_prepared()` 支持 `backing_fn` 自定义后续处理；pool message 的 `create_snap` 在存在 pin 时返回 `-EBUSY`；各结构初始化时创建锁/RB 树并清零计数。参考相关 hunk 第 11-33、38-117、120-135 行。
- `release` 的 `discard_new` 只在“确为本次新建、最后一个 pin 且所有持有者都释放 FREE”时移除映射；KEEP 胜出。头文件说明明确写道：成功是“durable initialization plus a discard pin, **not write admission**”。参考 [`P16-0006` 第 813-835 行](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/kernel/patches/P16-0006-thin-backing-lease.patch#L813-L835)。

作用：让上层 F2FS 能把“已固定物理映射”的区间作为可安全使用的容量；这不是普通 dm-thin 挂载所需的功能，且源码量和并发路径复杂度显著。

#### P16-0007：F2FS static backing envelope（约 650 行净新增）

文件：新建 `fs/f2fs/backing-envelope-core.h`、`fs/f2fs/backing-envelope.c`；修改 `fs/f2fs/Makefile`、`f2fs.h`、`checkpoint.c`、`gc.c`、`recovery.c`、`segment.c`、`segment.h`、`super.c`。

- 新增 `f2fs_backing_mount_probe()`、`f2fs_backing_active()` 等接口，以及管理 admitted/selected/required 位图、leases 列表与统计的 `struct f2fs_backing_envelope`。
- `f2fs_backing_bootstrap()` 在挂载早期读取 dm-thin 容量，拒绝不支持的模式（多设备、zoned、非 LFS、禁 checkpoint 等）；标记 SIT/checkpoint 中已有有效块需保留的区间，调用 `f2fs_backing_recovery_scan()` 保守扫描恢复链使用的块，为必须保留的 section 和额外 spare sections 选择 admitted 区域；以 `dm_thin_backing_prepare_pin()` 对 metadata 和新 chunk 做物理初始化/pin；建立 `alloc_segmap/alloc_secmap`、`user_limit`，再启用 `active`。参考 [`P16-0007` 第 412-556 行](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/kernel/patches/P16-0007-f2fs-backing-envelope.patch#L412-L556)。
- 修改段分配/释放路径，使 F2FS 的 `free_segments/free_sections` 与 `get_new_segment()` 等使用 envelope 的 admitted 视图；在恢复链/直接 I/O 等路径检查地址属于 admitted；`get_available_block_count()`、`utilization()`、`f2fs_statfs()` 改用 `f2fs_effective_user_blocks()`；`f2fs_resize_fs()`、remount、checkpoint disable 等路径在 envelope active 时拒绝。参考 [`P16-0007` 第 557-929 行](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/kernel/patches/P16-0007-f2fs-backing-envelope.patch#L557-L929)。
- 该文件的注释声明它是 **static lab envelope**：不改变原始 F2FS superblock/checkpoint 几何，运行期不扩容/回收，调用者必须在整个挂载生命周期排除 DM 重配。参考 [`P16-0007` 第 72-83 行](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/kernel/patches/P16-0007-f2fs-backing-envelope.patch#L72-L83)。

作用：让 F2FS 只在已被 dm-thin backing lease 保证的 section 范围内分配，避免在池满时把空间分配到一个没有物理 backing 的逻辑块。它处理的是“已提交空间的安全边界”，不是自动扩容。

#### P16-0008：F2FS 单 section 异步增长实验（约 830 行 patch，主体为 0007 的增量）

文件：修改 P16-0007 新建的 `fs/f2fs/backing-envelope.c`，另新增 `fs/f2fs/f2fs_backing_growth_core.h`，修改 `fs/f2fs/{data.c,f2fs.h,file.c,segment.c,super.c}`。

- 为 envelope 增加 `struct f2fs_growth_state` 状态机、一次仅一个增长的 worker `growth_worker()`、`growth_queue_locked()`、`growth_choose()`、`growth_prepare_section()` 和 `growth_section()`。
- 在空间余量低于 watermark、分配失败或取用新 section 时触发异步增长；worker 在 `segmap_lock`/`curseg_lock`/`sentry_lock` 下重新确认 SIT 和 maps，挑选一个 section，先通过 `dm_thin_backing_prepare_pin()` 准备/固定所需物理 chunk，再在成功后一次性发布 admitted bits、更新 free 计数和 `user_limit`；失败时退回本次临时 leases/停止状态机并设 1 秒 backoff。参考 [`P16-0008` 第 241-545 行](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/kernel/patches/P16-0008-f2fs-single-section-growth.patch#L241-L545)。
- 在 `data.c` 的直接 I/O mapped extent 检查(admitted)、`file.c` 的各类 shutdown 路径停止增长、`segment.c` 的取新段处触发增长、`super.c` 的写回/online/umount 流程启停。参考 [`P16-0008` 第 546-827 行](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/kernel/patches/P16-0008-f2fs-single-section-growth.patch#L546-L827)。

作用：缓解 0007 只允许静态 admitted 集合的限制，尝试在运行期一次准备并安全发布一个 F2FS section。仍无自动回收、持续增长或池满故障闭环的验证；参考 [`storage-protection.md`](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/docs/storage-protection.md) 说明异步增长候选未完成整核构建，且没有完成新内核的增长闭环。

### 3.4 参考 ROM / 厂商兼容补丁

#### P1-0001：required vendor interfaces（约 180 行新增）

- 在 `drivers/android/vendor_hooks.c` 导出 CMA、dma-heap、FUSE、RCU 等 vendor tracepoint 符号；在 `drivers/dma-buf/dma-heap.c` 增加分配延迟 hook；在 `fs/fuse/dev.c` 增加请求取用/结束扩展 hook；在 `kernel/rcu/` 增加 wait/boost hook；在 `mm/cma.c`、`mm/compaction.c`、`mm/readahead.c` 等增加 bypass/latency hook。
- 在 `init/Kconfig.gki` 增加 `GKI_DYNAMIC_TASK_STRUCT_SIZE`、`GKI_TASK_STRUCT_VENDOR_SIZE_MAX`（默认 512）；`init/init_task.c` 定义 `vendor_data_pad`；`init/main.c` 增加 `android_arch_task_struct_size` early param；`kernel/fork.c` 导出 `mmap_lock` init/free hooks。参考 [`P1` 第 5-35、251-283、301-347、431-565 行](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/devices/xiaomi/dada/kernel/P1-0001-required-vendor-interfaces.patch)。

作用：面向参考 OS4 Android 17 的 vendor 模块/接口 ABI，提供它们引用的 trace hook、GKI 动态 `task_struct` 等。它不提供任何 dm-thin/F2FS/分卷功能，也不是 OnePlus 5.15.180 的必需启动接口。

#### P10-0002：OS4 4.1.2 interfaces complete（23 行新增、1 行变化）

- 继续导出 `android_vh_put_super`、`android_vh_remove_mapping`、`android_vh_remove_mapping_failed`、`android_vh_filemap_get_folio_end`；在 `fs/super.c` 的 `generic_shutdown_super()`、`mm/vmscan.c` 的 `__remove_mapping()`、`mm/filemap.c` 的 `__filemap_get_folio()` 增加 trace；把 `mm/page_alloc.c` 的 `prep_new_page()` 由 `static` 改为导出给 GPL 模块使用。参考 [`P10`](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/devices/xiaomi/dada/kernel/P10-0002-os4-412-interfaces-complete.patch#L1-L132)。

作用：补齐特定 OS4 4.1.2 版本需要的 vendor hooks。它绑定参考 ROM 版本和参考内核的 folio/mm 实现，不适用于 OnePlus 第一阶段。

#### P16-0001：SELinux extended-permission / netlink xperm 兼容层（约 250 行新增、85 行删除，12 个 SELinux 文件）

- 给 `struct extended_perms_decision` 增加 `base_perm`，给 `extended_perms` 增加 `base_perms`，把 ioctl 扩展权限和新增的 netlink nlmsg 权限纳入同一套 AVC 缓存/决策/更新路径（`avc.c`、`services.c`、`avtab.h` 等）。
- 新增 policy capabilities：`userspace_initial_context`、`netlink_xperm`；增加 `AVTAB_XPERMS_NLMSG`、`nlmsg` 基础权限及 `nlmsg_sock_has_extended_perms()`；`selinux_nlmsg_lookup()` 在 `POLICYDB_CAP_NETLINK_XPERM` 开启时把支持的 netlink 类映射到通用 `..._NLMSG` 权限；调整初始 SID 中 init 的字符串与 task 标签初始化。参考 [`P16-0001` 关键片段](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/devices/xiaomi/dada/kernel/P16-0001-selinux-netlink-complete.patch#L1-L213)，以及该文件第 363-470、475-550 行。

作用：把较新的 SELinux 用户态策略特性回移到参考内核，支持参考 Android/HyperOS 策略中的 ioctl/netlink 扩展权限和初始上下文语义。它不是某个存储服务通用的 SELinux allow 规则；OnePlus 的第一阶段需要的是针对自家 init/服务写最小策略，而不是搬这套参考 ABI。若以后把 Android 17 用户态放到 5.15 上，才需要把它作为安全子系统回移重新评估；不能为了绕过 denial 直接启用。

---

## 4. A / B / C / D 兼容性分类表

主分类用于说明“从参考代码迁到本目标内核时面临的技术动作”；“第一阶段优先级”用于说明是否马上采用。因此，一个 A 类参数补丁仍可延后，而 C 类实验补丁也不会因为“暂时不用”就变成可直接回移。

| 补丁 | 主分类 | 静态判断 | 第一阶段优先级 |
| --- | --- | --- | --- |
| P1-0001 required vendor interfaces | **D** | 参考 OS4/Android17 vendor-hook 与 GKI 动态 task_struct ABI；与存储无关，OnePlus tree 不需要这套新增。若要强行用于旧树需大范围改写且无意义。 | 舍弃；不移植 |
| P2-0001 dm-thin inline crypto | **A** | 目标已有 `DM_TARGET_PASSES_CRYPTO` 定义和同类 target_type；只需给两个 target 加标志并调整上下文/版本号。`git apply --check` 仅因 `.version` 上下文 `1.23.0` vs 目标 `1.22.0` 失败。 | **最早加入**；正常加密数据路径必需 |
| P10-0002 OS4 interfaces complete | **D** | 参考 ROM 特定 trace hooks 及 `prep_new_page` 导出，依赖较新的 folio/vmscan 结构；不是通用多启动功能。 | 舍弃；不移植 |
| P16-0001 SELinux xperm/netlink | **D** | 较新 SELinux 策略 ABI 的大块回移，不是设备存储要求；OnePlus 原生 5.15+Android16 已有匹配策略。未来用 Android17 用户态时再单独做安全评估。 | 舍弃；不移植 |
| P16-0002 metadata checkpoint / tm shadow | **A** | 目标 5.15 有对应函数、字段和模式；dm-thin 的 4 个 hunk 全部匹配，transaction-manager 8 个 hunk 中仅 1 个因 `unsigned bucket` vs `unsigned int bucket` 上下文不匹配，其余匹配。需小改上下文。 | **尽早加入**；metadata 压力/长期写前 |
| P16-0003 capacity marker | **D** | 只写 `MODULE_VERSION("1.24.0-multios-cp2")`，供小米容量工具校验；对 dm-thin 功能无作用。文本上可加，但直接套会把 5.15 的版本标识写成 1.24，应避免。 | 不纳入；若以后用容量工具，改用自定义新标记（技术上很简单） |
| P16-0004 metadata reserve 32 MiB | **A** | 目标有同一个 `__set_metadata_reserve()` 和 `metadata_reserve` 字段；只需改常量/标记，但常量 8192 必须按 OnePlus 几何重算，不是可直接照搬的“最优值”。 | 首次点亮可延后；容量定型后纳入 |
| P16-0005 shared capacity statfs | **B** | DM 侧所需字段/API 在 5.15 存在；但 F2FS 的 SBI 枚举、debug 数组、`f2fs_statfs()` 局部变量、sysfs 属性列表、头文件包含上下文均有差异，需逐点适配；并访问 `dm-core.h` 内部 `dm_table` 字段，有内部 ABI 风险。 | **第一阶段研究/适配重点**；首次挂载后可接 |
| P16-0006 thin backing lease | **C** | 605 行新 dm-thin 内部代码，依赖 P16-0002/0005 新增 helper，并深度耦合 `struct pool`、`struct thin_c`、mapping 队列、prison、kcopyd、deferred-set。目标基础 helper 多存在，但源码结构和 6.6 不同，不能作为小补丁搬；未来需重设计/重写。 | 不纳入；仅以后容量保护课题考虑 |
| P16-0007 F2FS backing envelope | **C** | 深度改写 F2FS 段分配/恢复/statfs/sysfs/GC 和 quota 相关调用；依赖 0006 API；目标 F2FS 缺少其调用的 `sanity_check_node_chain()` 等较新实现，且大量 hunk 不匹配。需重写/重新验证。 | 不纳入 |
| P16-0008 single-section growth | **C** | 直接建立在 0007 新建文件/类型之上；新增异步状态机和大量 F2FS 写路径 hook。不能单独移植；原项目也未完成闭环验证。 | 不纳入；留待后续 |

### 4.1 辅助 `git apply --check` 结果（不是编译结果）

对 LF 规范化后的未修改目标工作树做只读 `git apply --check`：

- P2-0001：失败点仅在 `pool_target` 的 `.version = {1,23,0}` 上下文；目标为 `{1,22,0}`。
- P16-0002：dm-thin 4/4 通过；transaction-manager 首次只读检查因 `unsigned int bucket` 一行上下文失配停止。随后在独立临时副本做 reject 统计，确认 8 个 hunk 中 7 个直接匹配，仅该 hunk 待小改。
- P16-0003：文本检查通过（offset +28），但这只说明能加一行，不代表适用于目标版本号语义。
- P16-0004：metadata 常量 hunk 通过；标记 hunk 依赖 P16-0003，单独检查失败是预期的顺序依赖。
- P16-0005：新头文件不存在；dm-thin-metadata 和 dm-thin 的相关 hunk 能定位；F2FS 多处因上述结构差异失配。
- P16-0006/0007/0008：依赖前序新文件/helper 且新 F2FS API 不匹配，未通过；与 C 类判断一致。

---

## 5. 关键源码差异分析

### 5.1 `DM_THIN_PROVISIONING` 与依赖

目标 [`drivers/md/Kconfig:324-330`](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/drivers/md/Kconfig#L324-L330) 定义：

```text
config DM_THIN_PROVISIONING
       tristate "Thin provisioning target"
       depends on BLK_DEV_DM
       select DM_PERSISTENT_DATA
       select DM_BIO_PRISON
```

目标是 tristate 且无默认开启：

- [`drivers/md/Makefile:20,76`](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/drivers/md/Makefile#L20) 中 `dm-thin-pool-y += dm-thin.o dm-thin-metadata.o`，`obj-$(CONFIG_DM_THIN_PROVISIONING) += dm-thin-pool.o`。
- [`persistent-data/Kconfig:2-6`](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/drivers/md/persistent-data/Kconfig#L2-L6)：`DM_PERSISTENT_DATA` 也是 tristate，依赖 `BLK_DEV_DM`，选择 `LIBCRC32C`、`DM_BUFIO`。
- [`drivers/md/Kconfig:259-262`](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/drivers/md/Kconfig#L259-L262)：`DM_BIO_PRISON` 默认不显式开启，为 tristate。

目标公共树 [`arch/arm64/configs/gki_defconfig:333-334,339,586-591`](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/arch/arm64/configs/gki_defconfig#L333-L334) 已有 `CONFIG_BLK_DEV_DM=y`、`CONFIG_DM_CRYPT=y`、`CONFIG_DM_VERITY=y`、`CONFIG_F2FS_FS=y`、`CONFIG_F2FS_FS_SECURITY=y`、`CONFIG_F2FS_FS_COMPRESSION=y`、`CONFIG_FS_ENCRYPTION=y`、`CONFIG_FS_ENCRYPTION_INLINE_CRYPT=y`，但 **没有 `CONFIG_DM_THIN_PROVISIONING`**。辅助设备提交的 `arch/arm64/configs/vendor/kalama_GKI.config` 与 `kalama_consolidate.config` 中也没有该符号（该检查只覆盖这两个公开片段；crDroid 构建列表还引用 `vendor/oplus/kalama_GKI.config`，该文件不在本次读取的 OnePlusOSS 分支中，最终值需以实际构建的 `.config` 为准）。

结论：目标源码具备 dm-thin 的完整构建入口和依赖定义；**启用它是配置改动，不是移植参考补丁**。首次实验建议内置 `=y`，避免把 dm-thin 作为晚加载模块落入模块依赖/加载顺序的未知问题；`=m` 的理论可行性未评估。模块依赖自动选择是否与 OnePlus 的 GKI 模块策略相容也未知。

### 5.2 `DM_TARGET_PASSES_CRYPTO` 与 inline crypto 透传

目标 [`include/linux/device-mapper.h:282-283`](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/include/linux/device-mapper.h#L282-L283) 已有：

```c
#define DM_TARGET_PASSES_CRYPTO 0x00000100
#define dm_target_passes_crypto(type) ((type)->features & DM_TARGET_PASSES_CRYPTO)
```

但目标 [`drivers/md/dm-thin.c:4109-4127`](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/drivers/md/dm-thin.c#L4109-L4127) 的 `pool_target` features 只有 `DM_TARGET_SINGLETON | DM_TARGET_ALWAYS_WRITEABLE | DM_TARGET_IMMUTABLE`，[`dm-thin.c:4493-4507`](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/drivers/md/dm-thin.c#L4493-L4507) 的 `thin_target` 完全没有 `.features`；两者 `.version` 都是 `{1,22,0}`。

目标 [`drivers/md/dm-table.c:1358-1391`](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/drivers/md/dm-table.c#L1358-L1391) 的 `dm_table_construct_keyslot_manager()` 逻辑是：

- 初始化 pass-through keyslot manager，允许模式全开，features 包括 `BLK_CRYPTO_FEATURE_STANDARD_KEYS | BLK_CRYPTO_FEATURE_WRAPPED_KEYS`（第 1372-1378 行）；
- 遍历每个 target：若不支持 `dm_target_passes_crypto()`，就 `blk_ksm_intersect_modes(ksm, NULL)` 并 `break`，即上层表不获得任何硬件 inline crypto 能力；
- 对通过的 target 调用 `iterate_devices(..., device_intersect_crypto_modes, ksm)` 取底层支持的公共能力。

因此 P2 需要同时给 `thin_target`（F2FS 所在的顶层 target）和 `thin-pool` target（数据设备的表）声明能力；仅给其中一个会留下能力截断点。目标 [`thin_iterate_devices()`](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/drivers/md/dm-thin.c#L4459-L4479) 会把底层 `tc->pool_dev` 的范围交给能力交集回调，所以接口路径本身具备。

配置方面，目标 `gki_defconfig` 第 112-113 行有 `CONFIG_BLK_INLINE_ENCRYPTION=y` 和 `CONFIG_BLK_INLINE_ENCRYPTION_FALLBACK=y`，第 590-591 行有 `CONFIG_FS_ENCRYPTION=y`、`CONFIG_FS_ENCRYPTION_INLINE_CRYPT=y`。**这并不证明 dm-thin 已支持硬件 inline crypto。** 恰恰因为 fallback 也开启，未加 P2 时系统可能退化到软件加密而不是直接失败，从而让“能挂载”掩盖能力缺失；静态审计无法确定实际路径和性能，需要运行时检查队列 keyslot manager/加密模式/`bio_crypt` 行为。

### 5.3 dm-thin metadata / checkpoint 接口差异

P16-0002 对照结果最接近：

- 目标 [`dm-thin.c:993`](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/drivers/md/dm-thin.c#L993) 有 `process_prepared_mapping()`，在第 1000-1012 行附近执行 `dm_thin_insert_block()`；目标 [`dm-thin.c:1059`](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/drivers/md/dm-thin.c#L1059) 的 `process_prepared_discard_no_passdown()` 同样在 `dm_thin_remove_range()` 前没有空间检查。补丁插入点均能定位。
- 目标 [`dm-thin.c:1492-1508`](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/drivers/md/dm-thin.c#L1492-L1508) 的 `commit()` 和 [`dm-thin.c:1522-1575`](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/drivers/md/dm-thin.c#L1522-L1575) 的 `alloc_data_block()` 展示既有数据空间重试（`dm_pool_get_free_block_count` → 空则 `commit(pool)` → 再查 → `-ENOSPC` → `PM_OUT_OF_DATA_SPACE`）。补丁新增 helper 沿用既有模式，但对象是 metadata 空闲块。
- 目标 [`dm-thin-metadata.c:182-211`](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/drivers/md/dm-thin-metadata.c#L182-L211) 有 `root_lock`、`trans_id`、`flags`、`metadata_reserve`、`fail_io` 字段；[`dm_pool_get_free_block_count()` / `dm_pool_get_free_metadata_block_count()`](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/drivers/md/dm-thin-metadata.c#L1956-L1987) 接口存在。helper 的调用兼容。
- 目标 [`dm-transaction-manager.c:124-137`](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/drivers/md/persistent-data/dm-transaction-manager.c#L124-L137) 的 `insert_shadow()` 仍是 `void` + `kmalloc` 失败静默；[`dm_tm_pre_commit()`:207](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/drivers/md/persistent-data/dm-transaction-manager.c#L207)、[`dm_tm_commit()`:222](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/drivers/md/persistent-data/dm-transaction-manager.c#L222)、[`dm_tm_new_block()`:234](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/drivers/md/persistent-data/dm-transaction-manager.c#L234)、[`__shadow_block()`:263](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/drivers/md/persistent-data/dm-transaction-manager.c#L263)、[`dm_tm_shadow_block()`:303](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/drivers/md/persistent-data/dm-transaction-manager.c#L303) 全部存在且控制流与参考补丁上下文对应。唯一明确文本差异是 `unsigned bucket` vs `unsigned int bucket`，以及行偏移。

**静态结论：** P16-0002 的移植屏障很小，适用于 A；但“修改 shadow 分配错误处理”本身涉及 memory pressure 和事务提交，在未编译和运行前不能把它视为已保证。

### 5.4 F2FS `statfs`、容量反馈与越界语义

目标 F2FS 与参考 6.6.118 的差异可直接从 P16-0005 的失配位置看出：

| 位置 | 参考补丁期望 | 目标 5.15.180 事实 |
| --- | --- | --- |
| `fs/f2fs/f2fs.h` SBI 标志 | 在 `SBI_IS_WRITABLE` 后加 `SBI_SHARED_POOL_CAPACITY`，并以 `MAX_SBI_FLAG` 作结束哨兵 | 目标 [`f2fs.h:1361-1377`](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/fs/f2fs/f2fs.h#L1361-L1377) 枚举只有到 `SBI_IS_FREEZING` 的 15 项，没有 `SBI_IS_WRITABLE` 和 `MAX_SBI_FLAG`；新标志必须加在 `FREEZING` 后，`debug.c` 的 `s_flag[]` 同步处理。 |
| `fs/f2fs/debug.c` SBI 名称表 | 在 `[SBI_IS_WRITABLE]` 后登记新名 | 目标 [`debug.c:320-336`](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/fs/f2fs/debug.c#L320-L336) `s_flag[]` 无该槽位；需按新枚举重写。 |
| `fs/f2fs/sysfs.c` 只读属性 | 在 `features/current_reserved_blocks` 附近插入，表尾上下文有 `effective_lookup_mode` | 目标 [`sysfs.c:970`](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/fs/f2fs/sysfs.c#L970) 的 `F2FS_GENERAL_RO_ATTR` 宏和 [`sysfs.c:1037-1048`](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/fs/f2fs/sysfs.c#L1037-L1048) 属性列表存在 `unusable` 等额外项，且没有补丁表尾期望的 `effective_lookup_mode` 上下文；但 `shared_pool_capacity_show` 所需 `sysfs_emit` 在目标 F2FS 已使用。 |
| `fs/f2fs/super.c:1842-1893` 的 `f2fs_statfs()` | 局部变量列表含 `total_valid_node_count`；配额 block 后追加共享池 `min()` | 目标实际局部变量只有 `total_count, user_block_count, start_count, avail_node_count`（1847-1848）；[`f2fs_statfs()`](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/fs/f2fs/super.c#L1842-L1894) 逻辑和参考相近但需手动插桩。`fs/f2fs/f2fs.h` 的 include 顺序还多了 `buffer_head.h`、`crc32.h` 等，故上下文失配。 |
| `fs/f2fs/super.c` mount | 在 `f2fs_build_node_manager` 成功后加入早期 capacity 识别 | 目标在 [`super.c:4452-4457`](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/fs/f2fs/super.c#L4452-L4457) 有对应位置；放入时机仍需确保早于任何 dirty writes、晚于 `sbi`/最小锁初始化，具体以目标 fill_super 顺序为准。 |

DM 侧新函数所依赖的字段和 API 在目标存在：

- `pmd->root_lock`、`trans_id`、`flags`、`metadata_reserve`、`fail_io` 见 [`dm-thin-metadata.c:182-211`](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/drivers/md/dm-thin-metadata.c#L182-L211)，metadata 块为 4 KiB 的语义与目标 `BIO`/space-map 一致；目标有 `dm_sm_get_nr_blocks/get_nr_free` 等现有 helper。
- `dm_get_md()`/`dm_put()`、`dm_get_live_table()`/`dm_put_live_table()` 声明见 [`include/linux/device-mapper.h:444-447,555-556`](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/include/linux/device-mapper.h#L444-L447)，`dm_suspended_md()`/`dm_suspended_internally_md()` 在 [`drivers/md/dm.h:149-154`](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/drivers/md/dm.h#L149-L154) 与 [`dm.c:2816,2826`](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/drivers/md/dm.c#L2816) 存在；`dm_table_get_target()` 在 [`dm-table.c:1528`](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/drivers/md/dm-table.c#L1528) 定义，原型在 `dm.h`。
- 目标 `struct dm_table` 的 [`num_targets` 字段](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/drivers/md/dm-core.h#L179) 及 `struct pool`/`struct thin_c` 字段可被 patch 包含 `dm-core.h` 后访问。可是 [`dm-core.h:32-36`](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/drivers/md/dm-core.h#L32-L36) 本身写明 target 不应直接解引用 mapped_device/dm_table；参考补丁这样做属于依赖 DM 内部实现，是 B 类适配风险点，不能当成稳定 uAPI。
- target F2FS 的 `current_reserved_blocks`、`root_reserved_blocks`、`stat_lock`、`f2fs_is_multi_device()` 均存在：[`f2fs.h:181`](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/fs/f2fs/f2fs.h#L181)、[`f2fs.h:1928-1929`](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/fs/f2fs/f2fs.h#L1928-L1929)、[`f2fs.h:2139`](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/fs/f2fs/f2fs.h#L2139)；实现需按目标 `fs/f2fs/super.c` 与 sysfs 结构重新落点，而不是只改行号。

**容量反馈的语义：** F2FS 的 `f2fs_statfs()` 返回的是共享池当前空闲块预算的上限，不是物理保留；[`P16-0005` 头注释](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/kernel/patches/P16-0005-shared-pool-statfs.patch#L14) 与 sysfs 的 `enforcement=none` 都说明这一点。目标 F2FS 自身已有 `RESERVE_ROOT`/quota/`current_reserved_blocks` 逻辑（[`f2fs_statfs()` 第 1857-1871 行](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/fs/f2fs/super.c#L1857-L1871)），适配时必须确认 `min()` 不重复扣除、不把 `f_bavail` 重新抛高，也不破坏项目配额结果。

### 5.5 dm-thin 的错误处理与空间耗尽行为

- **数据块不足（现有 5.15 路径）**：`alloc_data_block()` 在 `free_blocks == 0` 时尝试 `commit(pool)` 后重查；仍为零则 `set_pool_mode(pool, PM_OUT_OF_DATA_SPACE)` 返回 `-ENOSPC`（目标 `dm-thin.c:1539-1556`）。目标 `enum pool_mode` 包括 `PM_OUT_OF_DATA_SPACE`、`PM_OUT_OF_METADATA_SPACE`、`PM_READ_ONLY`、`PM_FAIL`（`dm-thin.c:200-210`）。P16-0002 **不改**这条数据空间重试路径，也不改变 dm-thin 的 no-space timeout 策略。
- **metadata 不足（P16-0002 增强）**：无该补丁时，准备映射/丢弃可能在真正 insert/remove 前耗尽 metadata；补丁先检查空闲 metadata、必要时 commit，再决定失败；transaction-manager 还会阻止 `shadow_info` 静默丢失后继续提交。它仍是错误处理强化，不是写入预留。
- **共享池写满（实验 0006-0008）**：P16-0006 只是对指定范围建立物理 backing pin；P16-0007 把 F2FS 可用段限制在 admitted 范围；P16-0008 在运行期准备一个额外 section。三者组合的意图是让新分配只落入有物理 backing 的范围。但参考 [`storage-protection.md`](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/docs/storage-protection.md) 记录：隔离小池写满时曾出现 ENOSPC、后续 checkpoint EIO 和 `CP_ERROR`；异步增长候选未完成整核构建和增长闭环。因此本审计**不把它们当作可用的空间耗尽保护**。
- 参考项目中 P16-0005 的注释把它称为 `Reporting snapshot only`；即使它工作，也不能防止在查询后其他写者消耗余量。若目标进入磁盘压力测试，必须先设计独立隔离环境；本任务未做任何此类测试。

### 5.6 Android 17 / 特定设备 / 厂商 / 版本耦合

逐文件搜索确认这 11 个补丁里**没有字面量** `dada`、`Xiaomi`、`HyperOS`、`OS4` 等字符串（P16-0003/P16-0004 有 `multios` 版本标记，P16-0004 注释有 `440GiB`）；这说明没有直接写设备路径或分区偏移，但**不说明它们与版本/厂商无关**：

| 补丁 | 硬编码/版本耦合性质 |
| --- | --- |
| P1-0001 | 为 Android 17 内核 `vendor_hooks`、动态 `task_struct`、较新 mm/RCU hook 集合补齐接口；GKI 配置和 hook ABI 是 OS4/Android17 特定，不适合 5.15.180 OnePlus Android16 原型。 |
| P10-0002 | 明确是 `OS4 4.1.2 interfaces complete`；依赖较新的 folio、vmscan、filemap 结构，绑定参考 ROM 版本，非通用功能。 |
| P16-0001 | 为较新 SELinux 策略特性（`userspace_initial_context`、`netlink_xperm`、base-perm xperms、`nlmsg` 类）做 ABI 回移；与 Android/HyperOS 用户态版本相关，不是 OnePlus 存储必需。 |
| P16-0003 / P16-0004 | 模块标记 `1.24.0-multios-cp2/cp3` 供参考容量工具识别；P16-0004 把 reserve 设为面向 `440GiB`、`1MiB chunks` 的 8192 个 metadata 块，是参考几何的数值政策，不能照搬到 OnePlus 的未知池几何。 |
| P16-0005 | DM 侧接口主要通用；F2FS 侧固定依赖 6.6.118 的 SBI 枚举、sysfs 属性表和 statfs 私有变量，必须按目标 F2FS 改写；变量名/锁/属性列表随内核版本变化。 |
| P16-0006 | 直接访问 6.6.118 dm-thin 私有 `struct pool` / `struct thin_c`、mapping 队列、prison 与 deferred-set；依赖 P16-0002/0005 新增 helper。虽基础 helper 在 5.15 存在，仍需大范围重写并锁定 DM 重配假设。 |
| P16-0007 / P16-0008 | 深度挂接 F2FS 的 segment、SIT、checkpoint、recovery、quota/space、iomap direct-I/O、shutdown 路径；以精确 6.6.118 F2FS 结构为基线。目标没有 `sanity_check_node_chain()`（在目标 `fs/f2fs` 搜索不到），且 `f2fs_iomap_begin()` 的 `blks_to_bytes()`/局部结构形态不同（目标 `data.c:4442-4487`）；只能重新设计和验证。 |

这些耦合也解释了为什么 `PORTING.md` 强调设备专属控制器、厂商补丁和恢复路径需要独立审查，而不能通过改代号或放宽校验来“支持新硬件”。

---

## 6. 暂时可以舍弃的补丁及理由

### 6.1 对 OnePlus 第一阶段应直接舍弃（D 类）

1. **P1-0001、P10-0002**：它们解决的是参考 HyperOS4/Android17 vendor 模块的 hook/GKI 接口可用性，不涉及 dm-thin、F2FS 或双份 `/data`。OnePlus 的原厂 5.15.180 内核和其自定义 ROM 已有本机型模块所需的接口；搬这些会引入大量无关 mm/RCU 改动和编译风险。
2. **P16-0001**：这是较新 SELinux 策略 ABI 的回移，不是多启动功能，也不是 OnePlus 的服务 SELinux 规则。没有证据表明 OnePlus 第一阶段需要它；带入反而改变安全子系统行为。若未来运行 Android17 用户态，应另立安全审计任务，不得直接套用以“解决一切 denial”。
3. **P16-0003**：仅加 `multios` 版本字符串，对首次创建 dm-thin 卷、FBE 读写、挂载均无作用。以后如果采用参考的容量生产 helper，可以用自选的版本标记替代，并同步修改校验端；不要直接把 5.15.180 的 dm-thin 标成 `1.24.0-multios-cp3`。

### 6.2 第一阶段不启用但保留研究价值的实验项（C 类）

- **P16-0006、P16-0007、P16-0008** 是容量保护实验，不是 dm-thin 使用前提，也不是 P2/P16-0005 的编译前置。将它们从第一阶段剥离，反而能先验证基础 dm-thin/FBE 双卷可启动，避免把未验证的 1000+ 行并发/分配逻辑混入首要问题。
- 这不代表它们永久无用：如果基础原型成功，且要研究“写满不坏”，可按 `0005 报告 → 0006 backing lease 及引脚语义 → 0007 static envelope → 0008 增长/回收` 的顺序另立任务。当前静态结论是未来也不应从 A/B 直接套，必须按 C 重新设计/验证。
- 参考项目自身已将它们列为实验，且未完成整核构建、真机增长闭环和池满安全写回。把它们当作第一阶段验收条件会使项目在起步时就不可能达成目标。

---

## 7. 尚未解决的问题与未知

1. **未编译**：没有运行 `make`、Kleaf/Bazel、Clang/LTO/CFI、modpost、BTF/DWARF 或模块链接；没有验证 5.15.180 下任何补丁/改动可以编译。尤其是 P16-0005 新增导出的符号、P16-0002 的 GFI_NOIO 失败路径，需编译和代码审查才能进入实现阶段。
2. **最终 kernel config 未定**：本文只看到 `gki_defconfig` 与两个 vendor 配置片段，未取得并审查完整合并后的 `.config`/OnePlus 私有片段；不能断言出厂内核绝不包含 dm-thin，只能断言不能假定它包含。需在实际构建输出上检查 `CONFIG_DM_THIN_PROVISIONING=y/m` 及依赖。
3. **inline crypto 行为未验证**：P2 静态可加，但目标 UFS/ICE、FBE `inlinecrypt_optimized`、wrapped-key 模式在 dm-thin + fallback 配置下的实际协商、keyslot、性能和错误路径均未知。需要运行时观察 keyslot manager 能力或加密模式，而不能只看能否挂载。
4. **锁与一致性的运行时语义未知**：P16-0005 的 `capacity_from_bdev()` 直接读取 5.15 `dm_table`/`dm-core.h` 结构并检查 suspended/mode；其与目标 DM 的表替换、SRCU、内部 suspend、事件号、pool `suspended` 的并发时序未验证。静态 API 存在不等于锁协议正确。
5. **metadata reserve 数值未定**：P16-0004 的 32 MiB 是 440 GiB/1 MiB chunk 参考策略；OnePlus 的池大小、chunk、单/双 thin ID、预计最大映射、metadata 设备大小和 checkpoint 需求未定。不能照搬 8192，也不能把 16 MiB 当作足够。
6. **F2FS 适配范围未定**：目标 F2FS 有 OnePlus/Android 配置差异和额外 include；P16-0005 的 hook 落点、quota/statfs 返回值交互、sysfs 生命周期、`SBI_SHARED_POOL_CAPACITY` 置位后的异常恢复均需后续逐行适配和测试。P16-0007/0008 涉及更广的段管理，未知更多。
7. **非内核前置未验证**：如何实际建立 OnePlus 上的 dm-thin 卷、metadata2/凭据隔离、init/fstab/SELinux、BootControl/Virtual A/B、GPT 与恢复路径，均不在本次补丁审计范围。本轮只回答了补丁兼容性，不能据此下结论说整机可启动。
8. **未验证实验项原项目自身也没有完整证据**：P16-0006～0008 的 statfs、失败与并发行为是实验代码；原项目文档明确不将其列为已验收能力。本审计没有运行任何功能/故障注入测试。
9. **版本/兼容性记录有快照差异**：公共内核分支为 PJA110_16.0.3.500 同步，辅助设备树为 16.0.2.400；配置片段不等于最终内核配置，也不等于实际运行内核。

---

## 8. 下一阶段建议（仅建议，未执行）

1. **建立独立的目标树工作分支**，先做“零参考补丁”的基线：仅复制/调整配置片段让最终 `.config` 出现 `CONFIG_DM_THIN_PROVISIONING=y`，编译未修改的 5.15.180 内核+配套模块并验证能启动（本任务未做）。记录最终 config、Clang/工具链、产物哈希及 `modinfo dm_thin_pool`。
2. **下一项只做 P2 的最小静态回移评审**：按目标 5.15 的两个 target_type 添加 `DM_TARGET_PASSES_CRYPTO`，统一 `.version`/模块标记策略；随后在隔离环境验证 FBE wrapped-key 与 keyslot 能力。把“可挂载”与“确实走 inline crypto”分开记录。
3. **适配 P16-0002 到 5.15.180**：修改唯一的 `unsigned bucket` 上下文，逐函数审查 `dm_tm_new_block`、`dm_tm_shadow_block`、`dm_tm_pre_commit`、`dm_tm_shadow_block` 的返回/清理路径；在未做压力/故障测试前只报告“静态适配/编译通过”，不报告已验证 metadata exhaustion 安全。
4. **单独立项设计 P16-0005**：先决定第一阶段是否需要在 F2FS/框架中显示真实共享余量；若要，按目标 F2FS 的枚举/statfs/sysfs 结构写适配补丁，保持 `enforcement=none` 的明确语义，禁止把它宣传为配额或写满保护。DM 侧函数是否长期依赖 `dm-core.h` 内部字段，建议在正式实现前重新评估是否有更稳定的查询接口。
5. **推迟 P16-0004 的数值决策**：等 OnePlus 池大小、chunk、metadata 设备规模与映射模型确定后，再算 reserve；在此之前保留默认值并明确其容量局限，不要照搬 32 MiB/440 GiB。
6. **P16-0006～0008 另立容量保护研究任务**：先完成参考项目本身的缺口（整核构建、故障矩阵、持续回收和冷启动），再讨论 5.15 重写；不要纳入首个双系统原型的验收。
7. **保持 P1/P10/P16-0001 不进入目标分支**：它们不是存储功能，属于参考 ROM 的兼容层；若后续改变目标用户态版本/安全策略，另设版本兼容性任务重新评估。
8. **在真正进入运行时前**：另行审查 OnePlus 的 dm-thin 用户态布局、metadata2、FBE/GateKeeper/KeyMint、Virtual A/B/OTA、fstab/init/SELinux 与恢复路径；本报告不对这些作实现或验证承诺。

---

## 9. 最后总结（直接回答本任务）

### 9.1 目前双系统基础功能最少需要哪些内核改动？

- **能创建 dm-thin pool/thin 设备并完成未加密 F2FS 读写的严格最小内核动作：仅开启 `CONFIG_DM_THIN_PROVISIONING`（及其自动依赖）。** 5.15.180 源码已实现 dm-thin，参考的 11 个补丁都不是这一步的必需条件。
- **若“基础功能”按 Android 实际数据路径（FBE、wrapped key、inlinecrypt）定义：至少还需 P2-0001。** 它给两个 dm-thin target 声明 inline crypto 透传能力；目标宏和核心 plumbing 已存在，静态上只需很少适配。
- **P16-0002 应作为最早加入的可靠性保护，不是首次挂载的编译前提。** 它处理 metadata 耗尽时准备映射/丢弃和 shadow 分配错误；推荐在任何持续写入、容量实验之前完成。
- **P16-0005 不是创建双卷或首次挂载的前提，但若希望 Android/F2FS 看到共享池真实余量，它是第一阶段应研究的下一项。** 它仅报告，不保护。
- 这些结论都只占内核层的一小部分；dm-thin 用户态创建/激活、独立 `/data` 的 fstab/加密与恢复不在参考这 11 个补丁内，本审计未涉及实现。

### 9.2 哪些改动是第一阶段必须研究的？

1. 在最终构建配置中启用并核实 `DM_THIN_PROVISIONING` 及 `DM_PERSISTENT_DATA`/`DM_BIO_PRISON`/`DM_BUFIO` 等依赖。
2. P2-0001 的最小适配，以及 dm-thin 下 FBE/wrapped-key inline crypto 的真实运行路径（要识别 fallback，不能只看挂载成功）。
3. P16-0002 的 5.15.180 适配和错误路径静态/后续编译审查；它属于双卷元数据可靠性问题。
4. P16-0005 的 F2FS 结构适配设计、statfs 预算语义，以及是否/何时在第一阶段启用容量反馈；同时明确它不是写满保护。
5. 等到 OnePlus 的池几何确定后，再研究 P16-0004 的 reserve 大小（不照搬参考值）。

### 9.3 哪些改动可以延后？

- **P16-0006、P16-0007、P16-0008**：容量保护实验，全部延后到基础双卷成功之后另立课题；在 5.15 若重启需按 C 类重写，不纳入第一阶段。
- **P16-0003**：只是参考容量工具使用的哨兵版本标记；不用参考工具即可省略，用则自定义新标记。
- **P16-0004**：首亮后、容量/geometry 确定后再纳入；技术上 A，但数值必须为目标机重算。
- **P1-0001、P10-0002、P16-0001**：参考 ROM/Android17/OS4 兼容层，OnePlus 第一阶段直接舍弃；如未来改变目标 ROM/用户态版本再另案。

### 9.4 本次结论中还有哪些未经编译或运行验证？

- 所有 A/B/C/D 分类均为静态阅读判断；未编译、未链接内核或模块，未加载 dm-thin，未挂载任何 F2FS，未做任何 inline crypto、keyslot、wrapped-key 运行验证。
- 未验证最终 OnePlus `.config`、KMI/CRC、LTO/CFI/BTF、模块加载时机与符号导出兼容；特别是 P16-0005 新增导出符号和 P16-0002 的内存分配错误处理，编译与运行结果均未知。
- 未验证目标 5.15.180 F2FS/DM 在各种工作负载下的锁、超时、错误恢复和空间耗尽行为；未验证任何实验容量保护代码的整核构建或真机行为。
- 未连接/操作任何真机，未涉及 GPT、userdata、解锁、恢复或 OTA。任何“可移植/可启动/安全”的强结论都必须留待后续编译、隔离测试和真机验证。

---

## 附录 A：固定源码链接索引

### A.1 参考补丁（固定 `ab54658943cc2153807545f6e788fd965a045b94`）

- [P1-0001](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/devices/xiaomi/dada/kernel/P1-0001-required-vendor-interfaces.patch)
- [P2-0001](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/kernel/patches/P2-0001-dm-thin-inline-crypto.patch)
- [P10-0002](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/devices/xiaomi/dada/kernel/P10-0002-os4-412-interfaces-complete.patch)
- [P16-0001](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/devices/xiaomi/dada/kernel/P16-0001-selinux-netlink-complete.patch)
- [P16-0002](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/kernel/patches/P16-0002-thin-metadata-checkpoint.patch)
- [P16-0003](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/kernel/patches/P16-0003-thin-capacity-marker.patch)
- [P16-0004](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/kernel/patches/P16-0004-thin-metadata-reserve-32m.patch)
- [P16-0005](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/kernel/patches/P16-0005-shared-pool-statfs.patch)
- [P16-0006](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/kernel/patches/P16-0006-thin-backing-lease.patch)
- [P16-0007](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/kernel/patches/P16-0007-f2fs-backing-envelope.patch)
- [P16-0008](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/kernel/patches/P16-0008-f2fs-single-section-growth.patch)
- [设备补丁清单 `device.json`](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/devices/xiaomi/dada/device.json)
- [README 的 8+3 说明](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/README.md)
- [PORTING.md](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/PORTING.md)
- [ARCHITECTURE.md](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/docs/ARCHITECTURE.md)
- [storage-protection.md](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/docs/storage-protection.md)
- [production_activation.h（容量版本校验常量）](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/storage/native/production_activation.h#L33-L40)

### A.2 OnePlus 5.15.180 目标源码（固定 `f73647f94c84f5eabcaa00500594e152a29a4d38`）

- [公共内核仓库](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/tree/oneplus/sm8550_b_16.0.0_ace_2_pro)
- [Makefile:1-5（5.15.180）](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/Makefile#L1-L5)
- [arch/arm64/configs/gki_defconfig](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/arch/arm64/configs/gki_defconfig)
- [drivers/md/Kconfig](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/drivers/md/Kconfig)
- [drivers/md/Makefile](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/drivers/md/Makefile)
- [drivers/md/dm-thin.c](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/drivers/md/dm-thin.c)
- [drivers/md/dm-thin-metadata.c](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/drivers/md/dm-thin-metadata.c)
- [drivers/md/dm-thin-metadata.h](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/drivers/md/dm-thin-metadata.h)
- [drivers/md/persistent-data/dm-transaction-manager.c](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/drivers/md/persistent-data/dm-transaction-manager.c)
- [drivers/md/persistent-data/Kconfig](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/drivers/md/persistent-data/Kconfig)
- [drivers/md/dm-table.c](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/drivers/md/dm-table.c)
- [drivers/md/dm-core.h](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/drivers/md/dm-core.h)
- [drivers/md/dm.h](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/drivers/md/dm.h)
- [drivers/md/dm.c](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/drivers/md/dm.c)
- [include/linux/device-mapper.h](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/include/linux/device-mapper.h)
- [fs/f2fs/f2fs.h](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/fs/f2fs/f2fs.h)
- [fs/f2fs/super.c](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/fs/f2fs/super.c)
- [fs/f2fs/sysfs.c](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/fs/f2fs/sysfs.c)
- [fs/f2fs/debug.c](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/fs/f2fs/debug.c)
- [fs/f2fs/data.c](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/fs/f2fs/data.c)
- [fs/f2fs/recovery.c](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/fs/f2fs/recovery.c)
- [fs/f2fs/checkpoint.c](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/f73647f94c84f5eabcaa00500594e152a29a4d38/fs/f2fs/checkpoint.c)

### A.3 辅助设备配置（固定 `30483bd5380464b2fcdec9d5002ba4e4086620a0`）

- [kalama_GKI.config](https://github.com/OnePlusOSS/android_kernel_oneplus_sm8550/blob/30483bd5380464b2fcdec9d5002ba4e4086620a0/arch/arm64/configs/vendor/kalama_GKI.config)
- [kalama_consolidate.config](https://github.com/OnePlusOSS/android_kernel_oneplus_sm8550/blob/30483bd5380464b2fcdec9d5002ba4e4086620a0/arch/arm64/configs/vendor/kalama_consolidate.config)
- [分支页面](https://github.com/OnePlusOSS/android_kernel_oneplus_sm8550/tree/oneplus/sm8550_b_16.0.0_ace_2_pro)

---

## 附录 B：审计方法与限制

- 参考补丁顺序与摘要校验：读取 `device.json`，用 SHA-256 对 11 个补丁实算，全部匹配；`kernel/patches/` 8 个 + `devices/xiaomi/dada/kernel/` 3 个。
- 目标源码：稀疏检出公共内核分支的 `drivers/md`、`fs/f2fs`、`include/linux/device-mapper.h`、相关块/加密/文件系统头文件、`arch/arm64/configs/gki_defconfig` 和 `Makefile`；实际读取文件为固定提交的 blob。
- `git apply --check` 只做文本匹配，不写文件；另外的 reject 统计只在系统临时目录的一次性副本上做，用于定位不匹配 hunk，不构成移植或编译。
- **本报告没有实际修改参考项目或 OnePlus 源码，没有运行内核构建，没有连接或操作真机。** A 类及其余所有类别均须在下一阶段经编译、静态/dynamic 检查后重新评估。
