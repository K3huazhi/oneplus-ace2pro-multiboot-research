# Task 06 选项评估：回滚官方 ColorOS 16

> 更新时间：2026-12-25 00:21（Asia/Shanghai）  
> 触发：用户说明当前 Android 17 / `PJA110_17.0.2.301(CN01)` 是第三方移植系统（ColorOS 17 并非 OnePlus 官方为 PJA110 发布）。  
> 状态：**方向评估，尚未开始回滚或写机。**  
> **2026-12-25 实测更新：** 用户已完成回滚，官方显示版本确为 `PJA110_16.0.3.500(CN01)`；运行内核版本串为 `…g6333b0dbc8ed`（厂商内部构建 hash），不等于公开同步提交 `f736…`。不要按本文第 3 节把“版本串包含 gf736”当作唯一验收条件；公开 OSS 同步提交与厂商内部构建 hash 不同是预期可能的，应结合提交消息、实际配置与 Full LTO 重建验证。最新只读复核见 [Task 07](task-07-post-rollback-audit.md)。

## 1. 结论

**可以回滚，而且这是目前比“等待官方 Android 17 源码”更现实的路线。** 但必须：

1. 回滚到与公开源码固定提交匹配的 **官方 PJA110 ColorOS 16 完整固件**，优先对齐 **`PJA110_16.0.3.500(CN01)`**（见下节），而不是任意一个 ColorOS 16 包；
2. 视为一次**会清空现有 userdata/root 状态的完整恢复**，先备份现有约 224 GiB 数据；
3. 回滚后先用只读方式核对官方系统版本、内核版本、配置和分区表，再决定是否继续 dm-thin 项目；回滚本身不构成刷 Task03 镜像的授权。

此前 Task04/Task05 的“实际运行内核 `g408877dae2c9` 与公开分支不匹配”依然是对当时机器的准确观察，但 **g408877 不是官方 PJA110 Android 17 基线，而是移植系统带来的内核**。因此不能由“公开仓库没有 Android 17 PJA110 分支”推出“官方 PJA110 没有可匹配源码”。回到官方 ColorOS 16 后，这个对应当前是明确存在的。

## 2. 公开源码与固件的对应关系

2026-12-25 重新查看 OnePlusOSS 分支的最新提交消息：

| 仓库 / 分支 | 固定提交 | 提交消息（第一行） | 作者时间 |
| --- | --- | --- | --- |
| `android_kernel_common_oneplus_sm8550` / `oneplus/sm8550_b_16.0.0_ace_2_pro` | **`f73647f94c84f5eabcaa00500594e152a29a4d38`** | **`Synchronize code for OnePlus PJA110_16.0.3.500(CN01)`** | 2026-03-11 |
| `android_kernel_modules_and_devicetree_oneplus_sm8550` / 同分支 | `de57127e10013d7269e791b43b8fce6718896e70` | `Synchronize code for OnePlus PJA110_16.0.3.500(CN01)` | 2026-03-11 |
| `android_kernel_oneplus_sm8550` / 同分支 | `30483bd5380464b2fcdec9d5002ba4e4086620a0` | `Synchronize code for OnePlus PJA110_16.0.2.400(CN01)` | 2025-12-25（该仓库自那时起最新；设备相关改动在 16.0.3.500 中沿用） |

对照：Task02 固定的 `oneplus_ace2_pro_b.xml` / 三棵源码树正是以上提交；构建出的未修改基线版本串为 `Linux version 5.15.180-android13-8-o-gf73647f94c84`。  
因此**官方 ColorOS 16 目标应优先选择 `PJA110_16.0.3.500(CN01)`**，这样才能与 `f736…` 的 common/modules 同步。  
例如 `PJA110_16.0.2.400(CN01)` 对应的是更早的 common `70eb545f2666` / modules `ecb0f4631d4d`，不是当前 Task03 的基线。其他更高/更低版本也需要逐个核对提交或回滚后实测内核版本，不能只凭“ColorOS 16”字样判断。

来源链接：

- <https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/commit/f73647f94c84f5eabcaa00500594e152a29a4d38>
- <https://github.com/OnePlusOSS/android_kernel_common_oneplus_sm8550/commits/oneplus/sm8550_b_16.0.0_ace_2_pro>
- <https://github.com/OnePlusOSS/android_kernel_modules_and_devicetree_oneplus_sm8550/commits/oneplus/sm8550_b_16.0.0_ace_2_pro>

## 3. 回滚后应如何确认成功

回滚官方固件并首次启动后，只读核对，暂不刷 Task03：

1. `getprop ro.build.display.id` / 指纹：应为 PJA110 官方 `16.0.3.500(CN01)`（具体字符串以官方包为准，并能与 `PJA110_16.0.3.500(CN01)` 对应）。
2. `/proc/version` / `uname -srvm`：应核对是否包含 `gf73647f94c84`，且为 5.15.180；如果版本串不是 `f736…`，先停止后续刷写，重新比对官方包的源码/基线。
3. `/proc/config.gz`：确认 dm-thin 仍未启用，FBE/inline crypto/F2FS、CFI、MODVERSIONS 等与 Task02 基线一致；同时记录实际 GKI-only 配置。
4. 再次只读审计 GPT 和 `metadata`/`userdata` 初始状态；官方回滚会重新创建 userdata 和分区内容，之前 Task04 的数字不保证逐字节相同。
5. 验证是否可以正常开机、解锁、ADB、信号/相机等基础功能，并确认恢复路径有效。

只有以上核对通过，并且 `f736…` 与官方内核匹配，Task03 的配置/补丁才有可继续验证的基线；届时仍建议用 **Full LTO** 按官方配置重建，而不是直接刷 Task03 的 Thin LTO 产物。

## 4. 回滚前置条件与风险

### 必须准备

- **完整备份**：现有 `/data` 约 224 GiB 使用量；备份到手机以外，并验证能恢复常用数据。回滚官方固件通常会清空 userdata，KernelSU/root、模块和当前移植系统设置不会保留。
- **正确的官方完整固件包**：PJA110 CN 版，目标 `16.0.3.500(CN01)`；优先官方完整 OTA/fastboot 包，不用只适用于其他地区/机型的包，不混用移植版的 boot/vendor/dtbo/modems。
- **回滚/救砖路径**：确认需要用 fastboot 还是 EDL/售后工具；准备稳定电源和 USB 线。设备 Bootloader 当前为 orange/已解锁，保持解锁状态直到官方系统验证通过，**不要急于重新锁定**。
- **确认移植版留下的底层状态**：当前 ColorOS 17 是第三方移植，可能替换过 boot/init_boot/vendor_boot/dtbo/vendor_dlkm/固件子分区或 modem 等；需要按你安装移植版时的方法，使用与原移植包兼容的官方 ColorOS 16 完整恢复方式。若无法确认当前底包/回滚索引和恢复包，先暂停。

### 风险

- **数据清空**；不要在没有已验证备份的手机上操作。
- **无法开机/进入恢复模式**的风险，尤其是混合刷入官方 ColorOS 16 与移植版残留分区、或区域版本不匹配时；应使用完整官方包做一次干净恢复，而不是只替换 `boot`/`super.img`。
- **Bootloader 重锁风险**：保持解锁；重锁只能在完整官方系统、确认可开机且接受数据清除后进行，当前不建议。
- **回滚后≠可安装 dm-thin**：匹配源码只解除第一道阻塞；还需要 Full LTO 重建、KMI/模块/DTB 对照、dm-thin 布局改造、FBE/root 集成、备份与恢复演练。仍不能直接刷 Task02/03 产物。

## 5. 建议执行顺序（需要用户确认后）

1. 用户确认接受回滚清空数据，并选择/提供官方 `PJA110_16.0.3.500(CN01)` 完整固件来源。
2. 备份现有数据并验证；记录当前 Bootloader 解锁状态；不重锁。
3. 在明确授权下，用官方完整固件恢复到 ColorOS 16；本阶段暂未执行任何刷写。
4. 回滚成功后按第 3 节只读核对内核/配置/GPT，确认 `f736…` 基线。
5. 从匹配的官方状态开始：默认 Full LTO 重建 Task03 补丁组合 → 真机实验机路线；仍先在可恢复前提下验证。

## 6. 当前状态

- 尚未下载、解压或刷入任何固件；手机未修改。
- 需要用户明确：是否接受清空现有数据回滚，是否已有 `PJA110_16.0.3.500(CN01)` 完整官方包/可用的回滚方法。
