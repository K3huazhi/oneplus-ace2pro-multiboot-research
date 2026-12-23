# 一加 Ace 2 Pro（PJA110 / xigua）移植 Android-Ultimate-MultiBoot 可行性研究报告

> 研究日期：2026-12-23  
> 性质：公开资料与源码桌面研究。未连接、未读取、未修改任何真机。  
> 结论口径：本文评估的是“能否在专用实验机上开展源码级移植研究”，不是刷机教程，也不代表已有可用安装包。

## 一、结论摘要

**有条件可行，属于中等偏上的源码移植课题；不能把小米 15 的成果直接刷到一加 Ace 2 Pro 上，也不建议在主力机或唯一数据副本上尝试。**

| 评估项 | 判断 | 依据摘要 |
| --- | --- | --- |
| 硬件平台 | 较适合 | 骁龙 8 Gen 2（SM8550）、4 KiB 页、12/16/24 GB RAM、256 GB/512 GB/1 TB UFS 4.0，内存和闪存规格不是瓶颈。 |
| 内核可改造性 | 可行，但需实质回移 | 一加官方公开了该机 5.15 内核源码；dm-thin 基础代码存在，但公开配置未启用，且参考补丁基于 Android 15 的 6.6.118，不是 5.15。 |
| 双系统运行环境 | 有现实基础 | crDroid 官方已为 `xigua` 发布 Android 17 构建并提供源码；至少可以把 AOSP 系 ROM 作为双方的基础，避免一开始就啃闭源 ColorOS。 |
| 存储重排 | **最高风险项之一，当前未知** | 参考方案的离线布局工具只接受“super 之后紧邻且位于末尾的 userdata”等严格条件；一加实际 GPT 顺序、间隙和可用表项尚未在本文中核实。 |
| 升级与槽位保护 | 必须重做 | 一加使用 Virtual A/B、vendor ramdisk 和备用槽复用；小米的四处 `vdc AB reuse` 文本匹配策略不能套用。 |
| 各自解锁与凭据隔离 | 难度最高，未验证 | 需要独立 metadata/元数据密钥、GateKeeper 用户命名空间及 KeyMint/wrapped key 适配；一加厂商服务与小米不同。 |
| 容量保护 | 尚不具备交付条件 | 原项目明确说明池满时仍可能出现 I/O 错误、`CP_ERROR` 和文件系统损坏；异步扩容未完成整机验证。 |
| 综合建议 | **先做只读审计和主机侧原型；通过门槛后再上专用机** | 若无法确认可解锁、可救砖、GPT 可安全改造，应直接判定不继续。 |

三个最重要的判断：

1. **一加 Ace 2 Pro 不是明显“不可能”的机型。** 它的 SoC、存储、页大小、官方内核源码和活跃的社区 ROM 都提供了移植起点。
2. **它不是换个机型名或安装切换模块就能支持的目标。** 参考实现是“内核补丁 + F2FS/dm-thin 改造 + 专用 init/SELinux + 两套定制 ROM + 专用恢复 + 切换模块”的整套工程，而该机在基线版本、更新链、凭据服务和分区上都与小米 15 不同。
3. **决定值不值得投入的不是跑分，而是三个门槛：** 合法获得 Bootloader 解锁资格；确认可恢复的救砖路径并取得安全可改造的存储布局；完成独立凭据隔离。任何一个无法确认，项目就不应进入写入阶段。

---

## 二、参考项目实际验证了什么，没验证什么

[Xiaomi15-MultiOS](https://github.com/Blue-ISE/Xiaomi15-MultiOS/blob/7851c7398247550e952bc250b914abd60b83215f/README.md) 是首个参考实现，[Android-Ultimate-MultiBoot](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/README.md) 是抽出的通用框架。两者都明确标注为**源码研究版，不能直接刷机**，并说明单独安装切换模块无法创建双系统。

### 2.1 已有证据

- 原工程在**一台国行小米 15（`dada`，SM8750，512 GB）** 上让 HyperOS 4 系的 A 槽与 PixelOS 17.0 的 B 槽各自启动、各自解锁进入桌面；B→A、A→B 两个方向都有成功记录。
- 两侧各有独立 F2FS 数据卷和用户凭据，保留 FBE 与元数据加密；切换后原有测试标记和各自密码仍可用。
- 已有真机容量反馈：两侧的 F2FS/FUSE 与框架接口能读到共享池余量，设置页大致对应。
- 通用框架在小米 15 清单中列有 **11 个内核补丁**：8 个构成双安卓基线，另外 3 个是容量保护实验。参考配置使用 Android Common Kernel 6.6.118 系列、4 KiB 页、440 GiB 物理数据池、1 GiB thin 元数据、1 MiB 分配粒度；A、B 各映射为 440 GiB 的独立逻辑卷。详见[架构与硬件基线](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/docs/ARCHITECTURE.md)和[参考设备清单](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/devices/xiaomi/dada/device.json)。

### 2.2 明确没有解决的部分

| 事项 | 原项目状态 |
| --- | --- |
| 新机型支持 | 没有。仓库的 OnePlus 页面写明“待贡献”“目前没有已验证机型、安装包或通用刷机流程”。 |
| 一键安装 / 无损迁移 | 没有。部分设备专属工具只生成离线提案，不能拼成无人值守的整机安装流程。 |
| 任意 ROM、OTA、后续系统升级 | 未验证。参考适配绑定精确 ROM、内核基线和安全策略；小米 15 的历史测试中也出现过切槽后无法启动或密码校验失败。 |
| 池满安全 | **未完成。** 小池隔离实验写满时出现 ENOSPC、后续 checkpoint 返回 EIO 和 `CP_ERROR`，该轮判定失败；其后只读故障回归仅覆盖特定 SIT 损坏样本。 |
| 异步扩容 / 回收 / 长期增长 | 未完成整核构建与真机闭环，仓库明确说不在真机验收范围内。 |
| 恶意系统之间的底层隔离 | 未证明。拥有底层写权限的系统仍可破坏共享池或另一侧。 |

证据来源：[README 的“哪些做过真机验证”](https://github.com/Blue-ISE/Xiaomi15-MultiOS/blob/7851c7398247550e952bc250b914abd60b83215f/README.md)、[真机实测与证据边界](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/docs/VERIFICATION.md)、[容量保护进度](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/docs/storage-protection.md)、[OnePlus 预留说明](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/devices/oneplus/README.md)。

> 这意味着：即使一加移植成功，第一阶段的合理目标也只是“两套定制系统能交替启动并保留各自数据”。不能把“池满不坏、自动回收、长期稳定升级”作为首个原型必须兑现的承诺。

---

## 三、一加 Ace 2 Pro 的平台画像

| 项目 | 已知事实 | 对移植的含义 |
| --- | --- | --- |
| 型号 / 代号 | PJA110，社区和设备树统一使用代号 `xigua`；crDroid 目标型号 `OP5943L1`。 | 找源码、ROM、内核分支时以 `xigua` / `PJA110` 为准，不要套用一加 11 的 `salami` 或其他 SM8550 机型。 |
| 硬件 | 骁龙 8 Gen 2（SM8550），12+256 GB、16+512 GB、24 GB+1 TB，LPDDR5X + UFS 4.0。 | ARM64、4 KiB 页、UFS 4.0；硬件类别与参考机接近，容量档可选择。 |
| 初始与后续系统 | 2023 年 8 月发布，出厂 Android 13 / ColorOS 13.1；后续有 ColorOS 14、15、16。一加官方内核仓库存在 `PJA110_15.0.0.850(CN01)` 和 `PJA110_16.0.3.500(CN01)` 的同步提交。 | 可以锁定某一官方基线来构建，但 ROM、内核、vendor blobs 必须版本配套；不能跨大版本混搭。 |
| 一加公开内核 | `OnePlusOSS/android_kernel_common_oneplus_sm8550`：Ace 2 Pro 的 ColorOS 15 分支为 **5.15.167**；Android 16 分支为 **5.15.180**。公开了源码，不代表公开了完整打包产物或安装流程。 | 有可复现改造的源码入口，但这是 Android 13 世代的 5.15 GKI，与小米 15 的 6.6 基线有代差。 |
| 内核配置形态 | `TARGET_KERNEL_CONFIG` 组合 `gki_defconfig`、`vendor/kalama_GKI.config`、`vendor/oplus/kalama_GKI.config`、`vendor/debugfs.config`；4 KiB 页，带模块、CFI/Modversions 等现代内核特性。 | 需要按官方/ROM 的构建体系编译完整内核与模块，不能只替换一个 `Image` 而忽略 `vendor_dlkm` 等模块的 KMI。 |
| 分区与更新 | A/B 更新、Virtual A/B、vendor ramdisk、动态分区；有独立 `boot`、`init_boot`、`vendor_boot`、`dtbo`、`recovery`、`metadata`。crDroid 树设定 `super` 为 16,106,127,360 字节（约 15 GiB），动态分区含 `system`、`system_ext`、`product`、`odm`、`vendor`、`vendor_dlkm`、`system_dlkm`。 | 和小米一样需要处理 A/B 备用槽被原系统回收的问题，但具体机制不能照抄。`super` 只有约 15 GiB，给两套系统镜像的容量安排必须重新核算。 |
| 数据加密 | 社区设备树 `fstab.default` 的 `/data` 为 F2FS，`fileencryption=...inlinecrypt_optimized+wrappedkey_v0`、`metadata_encryption=...wrappedkey_v0`、`keydirectory=/metadata/vold/metadata_encryption`。`/metadata` 也是独立 F2FS 分区。 | 必须证明 dm-thin 上的 inline crypto、wrapped key 和元数据加密都工作，不能只验证明文读写。参考项目正是因此需要一个 `DM_TARGET_PASSES_CRYPTO` 补丁。 |
| ROM 生态 | [crDroid 官方 xigua 页面](https://crdroid.net/xigua/13)列出 crDroid 13.2 / Android 17，构建日期 2026-12-14；[安装说明](https://crdroid.net/xigua/13/install)要求解锁 Bootloader 和 Android 16 基线固件，并列出 boot、dtbo、init_boot、vbmeta、vendor_boot、recovery 六类镜像。 | 相比只能修改闭源厂商包的机型，有活跃的 AOSP 系源码生态是明显加分项。第一原型优先基于可重复构建的自定义 ROM。 |
| Bootloader 解锁 | 解锁是任何自定义内核和双系统实验的前置条件，且会清除数据。一加在 2026-07-24 公布的新政提高 ColorOS 16 及以上机型的深度测试门槛：账号注册满 60 天、实名人脸认证、本机连续登录 7 天、30 天内无申请记录、一年不超过 4 台，审核约 7 个工作日、名额有效期 14 天（媒体转述官方公告）。社区对 Ace 2 Pro 具体是否豁免存在互相矛盾的说法。 | **必须按手上这台机器的当前固件、地区版本、账号和官方当时政策确认，不能凭旧教程假定“秒解”。** 若无法获得官方解锁资格，后续研究无意义。 |

主要来源：[一加 SM8550 公共内核仓库](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550)、[ColorOS 15 Ace 2 Pro 提交](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/commit/d338dcf7ece71629cf63e35f35c07c59787dc694)、[内核 Makefile](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/d338dcf7ece71629cf63e35f35c07c59787dc694/Makefile#L1-L5)、[crDroid xigua BoardConfig](https://github.com/crdroidandroid/android_device_oneplus_xigua/blob/2349dc16400403dd3ae04e8dd70cd8eba7bac348/BoardConfig.mk#L7-L9)、[crDroid SM8550 公共 BoardConfig](https://github.com/crdroidandroid/android_device_oneplus_sm8550-common/blob/5d7894d80710fedc5b59ef54d97fe60e9a265d92/BoardConfigCommon.mk#L7-L28)、[公共 fstab](https://github.com/crdroidandroid/android_device_oneplus_sm8550-common/blob/5d7894d80710fedc5b59ef54d97fe60e9a265d92/init/fstab.default#L45-L53)、[公共 common.mk](https://github.com/crdroidandroid/android_device_oneplus_sm8550-common/blob/5d7894d80710fedc5b59ef54d97fe60e9a265d92/common.mk#L10)、[IT之家对一加解锁新政的转述](https://m.ithome.com/html/981128.htm)。

---

## 四、逐项差距与可行性

### 4.1 内核：有源码，但参考补丁不能直接编译通过

| 工作项 | 目标机现状 | 判断与必要工作 |
| --- | --- | --- |
| dm-thin 基础能力 | 5.15.167 的 `drivers/md/Kconfig` 有 `DM_THIN_PROVISIONING`（tristate）。在本文检查的 OnePlusOSS Ace 2 Pro 公开树中，`gki_defconfig`、`vendor/kalama_GKI.config`、`vendor/kalama_consolidate.config` 均未设置它；未设置时默认不启用。 | **不能假定成品原厂内核已带 thin-pool target。** 必须以实际构建出的最终 `.config` 或运行中内核的能力为准；若要使用，需开启并构建，建议先评估内置 `=y`，同时检查 `DM_PERSISTENT_DATA`、`DM_BIO_PRISON`、`BLK_DEV_DM` 等依赖和镜像体积。 |
| dm-thin 内联加密 | 5.15.167 中 `pool_target`、`thin_target` 是版本 1.22，features 没有 `DM_TARGET_PASSES_CRYPTO`；头文件已经定义该标志。 | 参考的 [P2 补丁](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/kernel/patches/P2-0001-dm-thin-inline-crypto.patch) 只有 4 行新增、3 行删除，思路可移植到 1.22 的两个 target；但仍需处理版本号、vendor 差异并实测 inlinecrypt + wrappedkey，不能只凭补丁小就认为已兼容。 |
| thin 元数据检查点与容量标记 | 参考的 P16-0002/0003/0004 修改 dm-thin 元数据、checkpoint 和预留策略，基于 6.6.118 代码。 | 需要针对 5.15.167/180 的 `dm-thin.c`、`dm-thin-metadata.c` 和厂商改动逐块回移；属于核心存储路径修改，必须做完整编译、错误路径和断电/重挂测试。 |
| 共享池容量回传到 F2FS | P16-0005 修改 dm-thin、F2FS superblock/sysfs 等多个文件，向 `statfs` 提供共享池余量；是后续框架显示的基础。 | 5.15 F2FS 与参考 6.6 版本差异大，需独立回移和测试。它首先是一个**容量反馈**补丁，不提供分配前保证。 |
| 容量保护实验 | P16-0006/0007/0008 是实验项，原项目未完成整核验证。 | 不应纳入第一版移植范围。即便原样成功编译，也不能对外宣称“池满安全”。 |
| 设备专属补丁 | P1、P10 是 Android 17/厂商接口适配；P16-0001 是特定 SELinux/netlink 适配。 | 这些属于参考 ROM/小米设备的实现细节，**不要原样套用**。一加应加自己的 SELinux 域、属性和服务接口适配。 |
| 模块、KMI、AVB | 一加内核使用 GKI 镜像与众多 vendor/system DLKM，公开发布的模块和厂商二进制有版本绑定。 | dm-thin 若作为模块，需要确认 initramfs 加载时机、模块签名/vermagic 和 KMI；稳妥方向是把关键能力编入内核并重新生成完整启动链。只刷自定义 `boot` 而搭配不匹配的 `vendor_boot`/`vendor_dlkm` 很可能无法开机。 |

结论：**内核侧是明确的工程任务，不是理论不可行。** 纯启用 dm-thin、移植 7 行加密标志、打印容量，属于短周期可探索项；要把检查点/statfs/加密/模块/OTA 支持做到可启动且不损数据，属于中高工作量。

### 4.2 存储布局：必须先拿到真机 GPT，不能沿用小米几何

参考方案不是简单在 `/data` 里放两个镜像文件，而是从物理闪存切出 dm-thin 池（元数据区和数据区），再把两个独立 F2FS 逻辑卷映射到不同系统。它要修改 GPT，并创建 `multios_pool_data`、`multios_thin_meta`、`metadata2` 等角色；`metadata2` 用于 B 的独立元数据加密。

更关键的是，通用仓库的[离线布局提案工具](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/storage/thin_a_layout.py)有如下硬约束，失败即拒绝：

- 磁盘已存在 `super` 和 `userdata`，且工具只支持“**先 super、后 userdata**”的相邻布局；
- 被替换的 userdata 必须是**末尾分区**；`userdata` 后还有任何其他分区就不允许把尾部空间当可用空间；
- 需要足够的空闲 GPT 表项创建池数据、thin 元数据、可选的备份分区和 `metadata2`，并对齐到完整 MiB / 分配块；
- 只生成不可部署的离线提案，没有自动写入器。

对一加而言：

1. crDroid 的 BoardConfig 给出 `super` 约 15 GiB，但那是**ROM 构建配置**，不等于原厂各固件版本的实机 GPT 事实，更不包含各分区起止 LBA。
2. 公开 fastboot 信息能确认一加有独立的 `init_boot`、`vendor_boot` 等 A/B 分区，但本文没有拿到可信的完整 GPT 顺序、空隙和对齐数据，因此**不能确认 userdata 是否在末尾、是否与 super 相邻、metadata 的大小及是否方便新增 metadata2**。
3. 一加还有 `oplusreserve2`、`vm-data`、`vm-persist` 等厂商分区。它们可能占用尾部或相邻位置，不能按 Pixel 或小米的分区表猜测。
4. 若实际布局不满足条件，不代表绝对做不到，但需要重新设计分区方案，可能涉及移动/重建其他分区、重做 ROM 的 `lpmake`/`super` 容量，风险和工程量都会上一个台阶。**这是“继续做/停止”的关键决策点，不应先刷后看。**

即使布局通过，也绝不能把 440 GiB 这个参考数字带到一加：一加有 256 GB、512 GB、1 TB 三种容量；不同档位、不同 ROM 镜像体积、备份和保留空间都需要重新核算。任何写满池的实验都只允许在隔离文件后端进行，不能在手机上进行。

### 4.3 A/B、Virtual A/B 与 OTA：一加必须有自己的槽位保护

- 一加社区设备树显示 `AB_OTA_UPDATER := true`，并继承 `virtual_ab_ota/launch_with_vendor_ramdisk.mk`；`/data` 是 `latemount`，`/metadata` 是 `first_stage_mount`，核心启动镜像各自带 `slotselect`。
- 一加的 A/B 槽是**固件更新槽**，不是两套系统。若原系统后台更新或合并快照，备用的 B/A 槽应视为可回收空间，这与“另一个系统长期驻留该槽”直接冲突。
- 参考实现针对小米的特定 init 脚本，只识别四处精确的 `vdc AB reuse` 命令，并生成注释化补丁；文件变化就拒绝。该脚本明确是 `devices/xiaomi/dada` 专属实现（[源码](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/devices/xiaomi/dada/stock_ab_reuse_policy.py)）。一加使用自己的 OTA/快照/oplus 服务实现，**不能套用这四处匹配**。
- 必须定位一加系统中所有会复用非活动槽、刷写逻辑分区、清元数据或格式化 userdata 的路径；在原型中至少应关闭或隔离两侧自动更新，避免 OTA 在后台改写对方。切换模块也要在确认当前槽已启动完成、目标槽存在且未被更新占用后再调用 BootControl，并读回校验。
- crDroid 的安装流程仍会 `Format data`，其默认 `/data` 仍是物理 `userdata`。要让两套 ROM 真正挂到各自的 thin 逻辑卷，必须改两套系统的 fstab/init/格式化逻辑及恢复环境；**不能把“能在 crDroid 上刷机”误认为“接入了 thin 数据卷”。**

### 4.4 用户凭据、加密和 Android 框架：不是 dm-thin 自动赠送的能力

dm-thin 只共享物理块，不解决 Android 的安全域冲突。

- **元数据加密：** 两套系统如果都写同一个 `/metadata/vold/metadata_encryption`，会互相覆盖或触发全局清钥。参考用 `metadata2` 隔离 B，并修改了 fstab、密钥策略和首次初始化门。一加需要自己的独立 metadata 分区及路径，并验证用户 0 的凭据可跨多次切换保留。
- **GateKeeper / KeyMint / wrapped key：** 两个系统的用户 0 都使用相同的 Android 用户编号，硬件安全服务、认证命名空间和密钥库状态不能默认共存。参考工程对此有专门的 GateKeeper 策略和 wrapped-key 适配。一加的 Biometric/Face/UDFPS、Oplus 安全服务、KeyMint 与参考机不同，必须逐项验证解锁、指纹/人脸、应用私钥、支付和锁屏失败后的回退；只写一个“隔离文件”远不够。
- **SELinux/init：** 参考引入新 storage 域、激活事务、就绪信号和属性，并需要修改平台 SELinux/CIL 断言与 ROM 的 init。每个 ROM 版本都需要重新审计；不能简单 `setenforce 0` 当作完成。
- **容量反馈 UI：** 修的是 F2FS `statfs` 加 Android 的 `StorageStatsService.getFreeBytes`、`StorageManagerService.getAllocatableBytes`。参考脚本针对指定 `services.jar` DEX 的精确类和方法名做 smali 变换，换版本即失配。对一加应优先使用可编译的 AOSP 系 ROM，在自己的 framework 源码中改；若坚持把 ColorOS 作为一槽，只能做闭源二进制补丁并承担版本绑定风险，工作量明显更大。
- **切换界面：** 参考 KernelSU WebUI 模块写死 `xiaomi/dada` 的 ROM 校验、安装检查、系统名称和 BootControl 适配。它可以作为交互设计参考，不能直接用于一加。

### 4.5 选择哪两套系统

**建议：第一原型用两个可由源码独立构建的 AOSP 系 ROM，而不是“原厂 ColorOS + PixelOS”直接组合。**

- crDroid 官方已有 `xigua` Android 17 设备树、公共 SM8550 树、vendor blobs 和构建说明，证明可以走“自己编译系统与内核”的路线。
- 最省变量的做法，是以**同一个 Android 16 固件基线**和**同一套 5.15.180 KMI** 为基础，构建两个独立的 crDroid 源码变体（不同产品名/构建指纹、独立签名或至少可区分的系统身份）作为 A、B。这样可先把雷区集中在存储与凭据，而不是同时解决两套厂商 ROM 的差异。
- 如果其中一侧必须保留 ColorOS，再把它作为后续目标：需要从原厂包逆向改 fstab/vendor_boot/框架，并和自定义 ROM 的 firmware 基线对齐。它可能在日常功能上更完整，但对研究阶段是额外难度，不是捷径。
- 不论选哪套 ROM，都先固定到具体构建和固件版本，记录哈希，关闭自动更新。参考工程的失败记录中，一次改 ROM/槽位后出现的启动和认证问题并未全被归因，说明版本漂移到今天仍很危险。

---

## 五、建议的分阶段路线与每阶段“停止条件”

> 以下只是研究路线，不是刷机步骤。任何写入动作都应在备份、专用设备和已验证恢复路径齐备后，由机主另行决定。

### M0：只读审计与解锁资格（不改机）

交付：

1. 目标机型号/地区版/容量、当前 ColorOS 版本、安全补丁、A/B 活动槽及解锁状态确认。
2. 通过官方渠道确认本机当前固件是否可申请深度测试、是否已有资格；不购买“解锁码”，不使用非官方绕过。如果只能靠无法确认来源的高风险手段，结论应为不继续。
3. 在专用机的可恢复前提下，取得**脱敏后**的 GPT 起止 LBA、分区顺序、空闲表项、metadata 大小和 super/userdata 物理关系；核验公开固件是否可完整线刷/9008 恢复。
4. 选定两个 ROM 及其精确固件、设备树、内核仓库提交；确认能从公开源完整构建出未修改的可启动镜像（先在另一台或官方兼容方式验证构建物，研究机不写）。

**停止条件：** 未官方解锁；无可靠救砖；GPT 不满足改造条件又无法另行设计；无法从源重建目标 ROM/内核。

### M1：内核能力与隔离环境（大部分不需要真机）

1. 启用 `DM_THIN_PROVISIONING`，完成一次未修改功能的基线可启动构建。
2. 在 5.15.167 或 5.15.180 的精确基线上移植内联加密标志和容量回传补丁；先检查补丁应用、对象编译，再完整链接内核和模块。
3. 用普通文件/Loop 或 QEMU 隔离后端，验证双 thin ID、1 MiB chunk、独立 F2FS、inlinecrypt、卸载/重挂、冷态 `thin_check`、容量统计的一致性。
4. 仅在独立文件后端做低空间与失败注入；不得在手机写满。

**停止条件：** 内核/模块不能成对启动；inlinecrypt + wrappedkey 不工作；池满故障导致已有数据/检查点损坏且没有可接受的研究边界。

### M2：专用机上的双卷存储（可破坏数据）

1. 只在该机无任何个人数据、已有外部备份且恢复演练通过时，按单独评审的布局设计写入 GPT/thin 元数据。
2. 先让一次槽位启动并从 thin 逻辑卷挂载自己的 F2FS，确认 `/data` 真实来源、加密状态、已有测试文件可读。
3. 上第二卷；验证 A 写入或删除后，B 看到的物理池余量变化而 B 的测试数据仍单独存在。

**停止条件：** GPT 写入后无法回到已知可恢复状态；thin 挂载不稳定；共享池写满无安全拒绝；同一侧重启丢失数据。

### M3：双系统切换与隔离（整机原型）

1. 两套 ROM 分别使用独立数据卷、独立 metadata 与凭据；两个方向多次切换。
2. 每一侧用不同密码解锁，保留各自测试标记；检查指纹/人脸/KeyMint 不以“能进桌面”代替。
3. 确认两侧 fstab、selinux、init、framework 容量反馈、恢复环境均正确；禁用 OTA 或实现安全更新流程。
4. 用 BootControl 做切换只在此阶段处理，且先用人工 fastboot/recovery 方式验证；最后才做 KSU/WebUI 模块。

**验收记录至少包含：** 预期槽、实际槽、启动完成、存储就绪、真实用户解锁、各自数据标记、可操作桌面、双方各自的容量读数、切换后无对方数据泄露。任一项缺失只能报告部分成功。

### M4：容量保护（独立研究，不属于可用性承诺）

P16-0006～0008 的回移、持续回收、异常写回和长期稳定性应单独列课题；即使 M3 成功，也不能把“没有写满测试”当作“写满安全”。

---

## 六、工作量、风险与硬性停止条件

### 6.1 相对工作量判断

| 工作包 | 工程难度 | 不确定性 | 说明 |
| --- | --- | --- | --- |
| 解锁、固件与恢复确认 | 操作本身不难，门槛在资格 | 高 | 政策/账号/批次决定是否可做；解锁清数据。 |
| 内核启用 dm-thin、编译与基础启动 | 中 | 中 | 有公开源码和方法；要跑通一加自己的 GKI/DLKM 构建。 |
| P2 加密标志及 P16-0002～0005 回移 | 中—高 | 中—高 | 参考补丁基于 6.6.118；5.15 核心存储路径需重做并严格验证。 |
| 存储重新布局与独立 metadata2 | 高 | **高** | 依赖真实 GPT；错误会导致整盘不可挂载或数据全失。 |
| 两套 ROM、init/SELinux/框架适配 | 高 | 中—高 | AOSP 系 ROM 可从源码改；ColorOS 闭源改动更难。 |
| GateKeeper/KeyMint/wrapped key 隔离 | **很高** | **高** | 厂商专有实现，需硬件和多次冷启动验证，不能由 dm-thin 自动解决。 |
| OTA/备用槽保护与切换 | 中—高 | 中—高 | 必须先摸清一加 Virtual A/B 与 Oplus 更新逻辑。 |
| 池满保护/回收/扩容 | 很高，属于研究课题 | 很高 | 参考项目本身未完成；不应阻塞或冒充前三个阶段。 |

不给出“几周就能做完”的承诺：上述判断足以说明工作量，但所需时间取决于是否有具备 Android 内核、F2FS/dm、SELinux、厂商 ROM 适配经验的开发者，以及一加实际 GPT/解锁情况。可以负责地说：**M0 和 M1 的主机侧工作适合先立项；直接跳到真机重分区不合适。**

### 6.2 主要风险

1. **不可恢复的硬砖 / 数据永久丢失：** 改 GPT、覆盖 super、写入错误槽位或误格式化，可能连恢复环境也进不去。解锁 Bootloader 不等于有可用的底层救砖；Oplus 刷机工具/9008 授权仍有不确定性。
2. **加密与凭据损坏：** 错误清理 metadata、用户编号冲突或 wrapped key 失配会让手机“能开机但无法解锁”，且重新初始化会丢掉原数据；不同槽上的用户凭据可能相互覆盖。
3. **OTA / 后台任务静默破坏对方：** Virtual A/B 快照、更新合并、恢复出厂、clearKey 都可能把对方槽看成可回收空间。
4. **共享池耗尽：** 原项目已在隔离实验复现 I/O 错误和检查点失败；真机写满可能损坏其中一个甚至两个文件系统。
5. **版本绑定与防回滚：** ColorOS 大版本、基带/XBL 等固件有回滚限制。为追某个 ROM 而随意降级有额外风险，且 hash 固定也不代表可安全升级。
6. **安全边界被误读：** dm-thin 只是逻辑卷共享，不是安全隔离。两个有底层权限的 Android 仍可攻击共享物理层；该原型绝不能放支付密钥、唯一照片、工作资料等敏感数据。

**硬性停止条件：** 不能合法/官方获得解锁且不接受相应后果；没有经过演练的恢复方案；GPT 无安全可行方案；无法从源得到配套内核/vendor 模块；不能为两套系统隔离元数据与凭据；无法接受可能丢失整机数据。命中任一条都不应继续。

---

## 七、最终意见

一加 Ace 2 Pro 是一个**“值得做桌面预研和隔离原型、但不适合直接承诺整机结果”**的候选机型：

- **有利面：** SM8550、UFS 4.0、4 KiB 页、公开的 5.15 内核源码、活跃的 xigua 社区 ROM 生态，以及 crDroid 官方 Android 17 设备树与构建，解决了“没有 ROM 源码可改”的最大障碍之一。
- **不利面：** 5.15 与参考 6.6 的内核代差；dm-thin 默认未启用、内联加密 target 能力缺失；存储布局未知且重分区危险；OnePlus Virtual A/B、OPlus 安全服务和闭源组件均与小米不同；原项目连小米自己的池满保护都没收尾。
- **推荐决策：** 若机主有一台可牺牲的 PJA110、已确认官方解锁和救砖、愿意先做只读审计与主机测试，可以按 M0→M1→M2→M3 逐步推进；若只是想在主力机上“体验双系统”，当前答案是不建议。若目标是稳定、可日常使用、可自动更新、写满也不坏，当前证据不支持这种承诺。
- **下一步最合理交付物：** 一份针对具体机器的只读审计清单/结果（固件版本、槽位、解锁资格、完整 GPT 摘要、内核与 ROM 源码精确提交、恢复路径），以及一个不改真机的内核编译与普通文件 dm-thin 双卷实验。不是先找刷机包去写 `super` 或 `userdata`。

---

## 参考资料

### 参考项目（均固定到本文阅读的提交）

1. [Xiaomi15-MultiOS README](https://github.com/Blue-ISE/Xiaomi15-MultiOS/blob/7851c7398247550e952bc250b914abd60b83215f/README.md)
2. [Android-Ultimate-MultiBoot README](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/README.md)
3. [PORTING.md（移植指南与分阶段验收）](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/PORTING.md)
4. [ARCHITECTURE.md（参考硬件、软件锁定、补丁与上游）](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/docs/ARCHITECTURE.md)
5. [VERIFICATION.md（真机证据与失败记录）](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/docs/VERIFICATION.md)
6. [storage-protection.md（容量保护边界）](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/docs/storage-protection.md)
7. [OnePlus 设备目录说明](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/devices/oneplus/README.md)
8. [小米 15 设备清单与 11 个补丁](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/devices/xiaomi/dada/device.json)
9. [P2：dm-thin 内联加密标志补丁](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/kernel/patches/P2-0001-dm-thin-inline-crypto.patch)
10. [P16-0005：共享池容量与 F2FS statfs 补丁](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/kernel/patches/P16-0005-shared-pool-statfs.patch)
11. [小米备用槽复用处理脚本（设备专属）](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/devices/xiaomi/dada/stock_ab_reuse_policy.py)
12. [离线 Thin A 布局工具](https://github.com/Blue-ISE/Android-Ultimate-MultiBoot/blob/ab54658943cc2153807545f6e788fd965a045b94/storage/thin_a_layout.py)

### 一加 Ace 2 Pro 与内核/ROM

13. [OnePlusOSS SM8550 公共内核仓库](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550)
14. [Ace 2 Pro ColorOS 15 内核基线（Makefile 显示 5.15.167）](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/d338dcf7ece71629cf63e35f35c07c59787dc694/Makefile#L1-L5)
15. [同一内核的 dm-thin Kconfig](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/d338dcf7ece71629cf63e35f35c07c59787dc694/drivers/md/Kconfig#L320-L326)
16. [同一内核的 dm-thin target 定义（1.22，无加密透传标志）](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/d338dcf7ece71629cf63e35f35c07c59787dc694/drivers/md/dm-thin.c#L4109-L4116)
17. [同一内核的 DM_TARGET_PASSES_CRYPTO 标志](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/blob/d338dcf7ece71629cf63e35f35c07c59787dc694/include/linux/device-mapper.h#L280-L284)
18. [Ace 2 Pro ColorOS 16 内核分支（5.15.180）](https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/tree/oneplus/sm8550_b_16.0.0_ace_2_pro)
19. [一加官方 Ace 2 Pro 设备内核树](https://github.com/OnePlusOSS/android_kernel_oneplus_sm8550/tree/oneplus/sm8550_v_15.0.0_ace_2_pro)
20. [crDroid xigua 下载页（Android 17 / 2026-12-14 构建）](https://crdroid.net/xigua/13)
21. [crDroid xigua 安装说明（解锁、Android 16 固件、镜像清单）](https://crdroid.net/xigua/13/install)
22. [crDroid xigua 设备树 BoardConfig](https://github.com/crdroidandroid/android_device_oneplus_xigua/blob/2349dc16400403dd3ae04e8dd70cd8eba7bac348/BoardConfig.mk)
23. [crDroid xigua 的 proprietary-firmware 引脚](https://github.com/crdroidandroid/android_device_oneplus_xigua/blob/2349dc16400403dd3ae04e8dd70cd8eba7bac348/proprietary-firmware.txt)
24. [crDroid SM8550 公共 BoardConfig（A/B、内核配置、分区与 AVB）](https://github.com/crdroidandroid/android_device_oneplus_sm8550-common/blob/5d7894d80710fedc5b59ef54d97fe60e9a265d92/BoardConfigCommon.mk)
25. [crDroid SM8550 公共 fstab（metadata/userdata、inlinecrypt、wrappedkey）](https://github.com/crdroidandroid/android_device_oneplus_sm8550-common/blob/5d7894d80710fedc5b59ef54d97fe60e9a265d92/init/fstab.default)
26. [crDroid SM8550 公共 common.mk（Virtual A/B vendor ramdisk）](https://github.com/crdroidandroid/android_device_oneplus_sm8550-common/blob/5d7894d80710fedc5b59ef54d97fe60e9a265d92/common.mk#L10)

### 硬件、解锁政策与社区信息

27. [新华网：一加 Ace 2 Pro 发布，骁龙 8 Gen 2 + UFS 4.0，256 GB 起](https://www.xinhuanet.com.cn/tech/20230817/e07d3f5d2e0e4079b25c4dc7ab85e7b6/c.html)
28. [IT之家：一加调整深度测试 Bootloader 解锁申请条件（2026-07-24，转述官方公告）](https://m.ithome.com/html/981128.htm)
29. [bootloader-unlock-wall-of-shame 的 OnePlus 说明（社区汇总，仅作旁证）](https://github.com/zenfyrdev/bootloader-unlock-wall-of-shame/blob/bb7b27374673b49fd078f503d24554b850e97706/ru/brands/oneplus/README.md)

> 说明：参考项目代码只对其进行阅读与事实引用，不把外部页面中的任何指令当作操作指令。本文没有执行任何刷机、解锁、分区写入或真机读取命令。
