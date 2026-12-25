# Task 09：KMI/ABI 与启动链打包对照

> 时间：2026-12-26（Asia/Shanghai）  
> 范围：离线比较 Task02/Task03C/Task08；只读查询已 root 的官方 ColorOS16 设备。  
> **未刷机、未写入手机；以下结论来自离线产物与只读官方模块/配置。Task08 仍不可直接刷入。**

## 1. 结论摘要

1. **导出符号 KMI 在 Task02/Task03C/Task08 三套构建中一致**：三份 `Module.symvers` 都是 10,834 行、715,442 字节、相同符号/CRC 集合。Task02 与 Task08 **逐字节相同**（SHA-256 `2c58cf40…`）；Task03C Thin LTO 的差异仅是 **46 行顺序不同**，按行排序后的规范哈希与另外两份相同；解析 symbol→CRC 的差异数为 0。`gki-info.txt` 三者也相同（`6f28adc6…`）。→ dm-thin 配置、P2/P16 补丁与 PGO/Full LTO 没有改变 `Module.symvers` 中导出的符号/CRC；这是好消息，但**不等于**完整 KMI/启动/ABI 已证明。
2. **但是 Task08 的模块集与官方 ColorOS16 严重不一致——当前不可作为可刷的 vendor_dlkm：**
   - 官方 `/vendor_dlkm/lib/modules`：**386 个 `.ko`**（目录 392 项；`modules.load` 505 行/386 个唯一 basename）。
   - Task08 `out/dist`：**439 个 `.ko`**；两者交集只有 **292**，**官方独有 94 个、Task08 独有 147 个**。
   - 官方独有 94 个包含 `camera.ko`、`msm_drm.ko`、`msm_kgsl.ko`、`msm_video.ko`、`audio_*`、`wlan`/`qca_cld3_*`、`rmnet_*` 等大量相机/显示/GPU/音频/无线/视频/网络模块；这些**在 Task08 的 out/dist 里不存在**，不是单纯路径或压缩差异。
   - Task08 独有 147 个包含 `arm_smmu.ko`、`ufs_qcom.ko`、`ufshcd-crypto-qti.ko`、`clk-qcom.ko`、`pinctrl-kalama.ko`、`qcom_rpmh.ko` 等；这些在官方 vendor_dlkm 里不存在（可能已 built-in 或官方构建配置已变化）。
   - 原因线索高度指向：**`vendor/oplus/kernel/prebuilt/vendorsetup.sh` 在固定公开 modules 分支缺失**，构建日志首部报该文件不存在；后续 `EXT_MODULES` 没有纳入大量 `vendor/qcom/opensource`（camera/display/graphics/audio/wlan/video/rmnet）模块。另一个线索是官方模块 vermagic 为 **`5.15.180-gdc4a4a133fda`**，而 Task08 模块 vermagic 为 **`5.15.180-g30483bd53804-dirty`**；公开 device 仓库最新提交仍是 `30483bd53804`（消息对应 `PJA110_16.0.2.400`），并非已验证的 16.0.3.500 设备构建。**在补齐/核对厂商 prebuilt 设置和设备内核源码前，Task08 的 vendor_dlkm 不可用于真机。**
3. **`init_boot.img` 2048 字节的原因是打包缺少 GKI ramdisk 前提，产物是无效的最小 v0 头，不是最小可启动镜像。**
   - 本地解析 Task08 `init_boot.img`：`ANDROID!`，`kernel_size=0`、`ramdisk_size=0`、`page_size=2048`、`header_version=0`；只有 1 页（2048 B）。
   - `kernel_platform/build/kernel/build_utils.sh` 的逻辑：只有 `GKI_RAMDISK_PREBUILT_BINARY` 文件存在时，`MKINITBOOTIMG_ARGS` 才会加入 `--ramdisk <prebuilt>` 与 `--header_version 4`；否则只保留 `--output`，`mkbootimg` 仍静默生成最小 v0 头，日志也只打印“init_boot image created”。
   - 官方设备实际有独立 init_boot（Task07 前回滚前/移植版含约 2.86 MB ramdisk 的 v4 头；官方 ColorOS16 也正常启动），Task08 这个 2 KB v0 空头**不能作为 init_boot 刷入**。
   - Task08 `boot.img` 54,329,344 B：v4、`kernel_size=54,323,712` 与 Task08 Image 一致、ramdisk_size=0、header_size=1584，结构上像正常的 kernel-only boot；`vendor_boot.img` 4,935,680 B、magic VNDRBOOT；两者尚未真机验证。

## 2. KMI / Module.symvers 对照

证据：[module-symvers-compare.txt](task-09-evidence/module-symvers-compare.txt)

| 构建 | Module.symvers 字节/行 | 原始 SHA-256 | 规范（按行排序）SHA-256 |
| --- | --- | --- | --- |
| Task02 基线（Full LTO；未改源码） | 715,442 / 10,834 | `2c58cf40c6cef280d619527718ddfe011d2c5e59e971d0d93ff5d5209cd8cc61` | 相同（见证据文件） |
| Task03C（Thin LTO；dm-thin+P2+P16） | 715,442 / 10,834 | `f5f03985a41439d61933bb961f5abf9bf4e07af28d1fda7e7dd4593853cc171a` | 与 Task02 相同 |
| Task08（Full LTO+PGO；dm-thin+P2+P16） | 715,442 / 10,834 | `2c58cf40c6cef280d619527718ddfe011d2c5e59e971d0d93ff5d5209cd8cc61` | 与 Task02 相同 |

- Task02 → Task03C：46 行顺序不同（例如 `zlib_deflate` 与相邻导出行交换）；解析后 10,834 个 symbol 的 CRC/module/export 类型全部相同，差异 0。
- Task02 → Task08：原始文件完全相同，0 差异。
- `gki-info.txt` 两者/三者哈希均为 `6f28adc606091a5ce787e343876f70785d99837186a4b394fafa61dc82a046ff`；其 `KERNEL_RELEASE` 仍为 `5.15.180-android13-8-o-gf73647f94c84`。
- **解释：** 之前看到 Thin/Full 的 `Module.symvers` 哈希不同，曾怀疑 CRC 变化；实际只是 LTO 链接顺序导致行顺序不同。Task08 恢复了与 Task02 相同的字面输出，导出 KMI/CRC 没有被 dm-thin/P2/P16/PGO 改动。此结论限定于 `Module.symvers` 的表；完整 KMI、模块签名、实际 CFI/符号布局仍需真机/模块加载验证。

## 3. 官方模块清单 vs Task08 构建产物

证据：[module-inventory-compare.txt](task-09-evidence/module-inventory-compare.txt)、[official-vendor_dlkm-ls.txt](task-09-evidence/official-vendor_dlkm-ls.txt)、[official-vendor_dlkm-modules.load.txt](task-09-evidence/official-vendor_dlkm-modules.load.txt)、[task08-outdist-ko.txt](task-09-evidence/task08-outdist-ko.txt)

### 3.1 数据

- 官方 root 只读结果：`/vendor_dlkm/lib/modules` 392 项目录项，其中 **386 个 `.ko`**；`/vendor/lib/modules -> /vendor_dlkm/lib/modules` 是符号链接。`/vendor_dlkm/lib/modules/modules.load` 为 505 行，但唯一 basename 只有 386（存在重复行）。
- Task08：`out/dist` 有 **439 个 `.ko`**；`vendor_dlkm.modules.load` 292 行、`modules.load` 146 行、`system_dlkm.modules.load` 2 行（合计 440 行，含少量重复 basename/2 个 system_dlkm 模块）。两套模块集的 basename 交集为 **292**。

| 分类 | 数量 | 典型模块 |
| --- | ---: | --- |
| 官方与 Task08 均有（basename 交集） | 292 | `bam_dma.ko`、`cfg80211.ko`、`aw8697.ko`、`oplus_locking_strategy.ko` 等 |
| 官方独有 | **94** | `camera.ko`、`msm_drm.ko`、`msm_kgsl.ko`、`msm_video.ko`、`qca_cld3_kiwi.ko`、`wlan_firmware_service.ko`、`rmnet_core.ko`、`q6_dlkm.ko`、`wcd937x_dlkm.ko` 等 |
| Task08 独有 | **147** | `arm_smmu.ko`、`ufs_qcom.ko`、`ufshcd-crypto-qti.ko`、`clk-qcom.ko`、`pinctrl-kalama.ko`、`qcom_rpmh.ko`、`icc-rpmh.ko`、`socinfo.ko` 等 |

- 完整的官方独有/Task08 独有列表见 [module-inventory-compare.txt](task-09-evidence/module-inventory-compare.txt)。
- 官方 94 个“缺失”模块包括用户可见核心功能（相机/显示/GPU/视频/音频/无线/移动数据）。这不是可以忽略的“调试模块差异”；Task08 的 `vendor_dlkm.img` 44,265,472 B 与官方 `/dev/block/dm-6 vendor_dlkm_a` 的分区大小/内容语义也不可假设一致。
- 官方独有模块的大部分源码在公开树中存在（`vendor/qcom/opensource/camera-kernel`、`display-drivers`、`graphics-kernel`、`video-driver`、`audio-kernel`、`wlan`、`dataipa`、`datarmnet*` 等），但 Task08 的构建日志/清单没有把它们纳入 EXT_MODULES；最可能的直接原因是缺失 `vendor/oplus/kernel/prebuilt/vendorsetup.sh`，它本应提供厂商 EXT_MODULES/预编译配置。该文件在整个固定 b_16 公开分支中不存在，目前不能确认其完整内容；不能把它当作“空文件无害”。
- Task08 独有 147 个模块说明不仅缺模块，当前公开 device 配置/构建清单也和官方实际模块集合不一致；需要匹配的 device kernel source/config 或厂商 build 设置，不能仅靠把旧配置的模块补回去就宣称等价。

### 3.2 官方模块 vermagic 与 Task08 对比

证据：[vermagic-compare.txt](task-09-evidence/vermagic-compare.txt)（仅文本元数据，不提交厂商模块二进制）。

| 同名模块 | 官方 `/vendor_dlkm` | Task08 `out/dist` |
| --- | --- | --- |
| `bam_dma.ko` | 65,944 B；`vermagic=5.15.180-gdc4a4a133fda SMP preempt mod_unload modversions aarch64`；depends `qcom_ipc_logging` | 541,792 B；`vermagic=5.15.180-g30483bd53804-dirty SMP ...`；depends 相同 |
| `oplus_locking_strategy.ko` | 143,536 B；`vermagic=5.15.180-gdc4a4a133fda SMP ...`；depends `oplus_bsp_sched_assist` | 1,926,816 B；`vermagic=5.15.180-g30483bd53804-dirty SMP ...`；depends 相同 |

- 官方模块的 vermagic 后缀是 **`gdc4a4a133fda`**；Task08 模块后缀是 **`g30483bd53804-dirty`**。公开 device 仓库 `oneplus/sm8550_b_16.0.0_ace_2_pro` 最新提交是 `30483bd53804`（消息 `…PJA110_16.0.2.400(CN01)`）；官方 16.0.3.500 模块显然来自更新的设备/厂商构建状态（内部 hash 命名可与公开同步 hash 不同，但当前无法由公开 device 分支直接复现该集合）。
- 官方模块体积远小于 Task08（至少示例 8x/13x 差异），可能涉及 strip/debug info/构建选项等；这同样说明目前 Task08 模块打包并非官方等价。没有把官方模块加载到 Task08 内核试验（真机不可写真）。
- 官方运行 GKI 内核版本串为 `g6333b0dbc8ed`；官方 vendor 模块 vermagic 为 `gdc4a4a...`。这反映 GKI 内核与厂商模块/设备内核树分别构建的 Android 结构；不能仅把“内核与模块 vermagic 字符串相等”作为唯一验收，但更不能忽视当前**设备树/模块集合**的实质不一致。

## 4. init_boot / boot / vendor_boot 打包审计

证据：[init-boot-analysis.txt](task-09-evidence/init-boot-analysis.txt)

### 4.1 Task08 `init_boot.img` = 2048 B 的原因

本地解析 Task08 `out/dist/init_boot.img`：

```text
file size = 2048 bytes
magic = ANDROID!
v0 header fields: kernel_size=0, kernel_addr=0x10008000, ramdisk_size=0,
                  ramdisk_addr=0, second_size=0, tags_addr=0x10000100,
                  page_size=2048, header_version=0
```

这不是可启动的 v4 init_boot，而是 `mkbootimg` 在**没有 kernel 也没有 ramdisk 参数**时产出的最小头。对照 `kernel_platform/build/kernel/build_utils.sh`（约560–621行）：

```sh
if [ "${BOOT_IMAGE_HEADER_VERSION}" -ge "4" ] && [ -n "${BUILD_INIT_BOOT_IMG}" ]; then
    MKINITBOOTIMG_ARGS+=("--output" "${DIST_DIR}/init_boot.img")
fi
...
if [ -f "${GKI_RAMDISK_PREBUILT_BINARY}" ]; then
    if header>=4 && BUILD_INIT_BOOT_IMG; then
        MKINITBOOTIMG_ARGS+=("--ramdisk" "${GKI_RAMDISK_PREBUILT_BINARY}")
        MKINITBOOTIMG_ARGS+=("--header_version" "${BOOT_IMAGE_HEADER_VERSION}")
    ...
fi
...
"${MKBOOTIMG_PATH}" "${MKINITBOOTIMG_ARGS[@]}"
```

- 只有 `GKI_RAMDISK_PREBUILT_BINARY` 对应的预置 ramdisk 存在时，才会补 `--ramdisk` 和 `--header_version`。
- 本次 Task08 构建显然没有满足该文件/变量前提，导致 `mkbootimg` 以默认 v0 + 仅 `--output` 执行成功，日志仍输出 `init_boot image created at ...`，构建总退出码仍为 0。**这是静默错误，不是正常的最小 init_boot。**
- 这与此前 Task02 的打包记录、以及缺失 `vendor/oplus/kernel/prebuilt/vendorsetup.sh` 的厂商预置设置问题相符；具体应由厂商 build 变量/预置 ramdisk 的缺失来修复，而不是手动把 Task08 init_boot 缩短或忽略。
- 在修复 `init_boot` 打包并得到与官方同格式（header v4 + 适当 ramdisk）的产物前，**Task08 的 `boot.img` 即使看起来是正常 v4 kernel boot，也不能组成可刷启动链**。

### 4.2 其他头信息（仅离线产物）

- `boot.img`：54,329,344 B；`ANDROID!`；v4，`kernel_size=54,323,712` 与 `Image` 一致，`ramdisk_size=0`，`header_size=1584`。该布局对 GKI boot（kernel only）是合理的，但尚未在真机验证/签名。
- `vendor_boot.img`：4,935,680 B；magic `VNDRBOOT`；未验证 v4 vendor ramdisk/命令与官方一致。官方 vendor_boot_a 分区容量为 192 MiB，但这只是分区容量，不代表镜像有效大小。
- 官方 `/vendor_dlkm`、`/vendor_dlkm.img` 与 Task08 的差异已见第3节；`super.img` 只包含 `vendor_dlkm` 与 `system_dlkm`，不是完整 ROM。

## 5. 结论与下一步

### 当前结论

- **KMI/导出符号层面**：Task08 与 Task02 的 `Module.symvers` 字节相同，Task03C 只差行顺序；这是 Full LTO+PGO 重建的好结果，说明 dm-thin/P2/P16 没有改变导出的符号/CRC。
- **启动/模块打包层面**：Task08 仍有**两个阻断性问题**：
  1. 缺少 94 个官方 vendor 模块（相机/显示/GPU/音频/无线/网络等），并多出 147 个旧配置模块；官方模块 vermagic 使用 `gdc4a4a133fda`，Task08 使用 `g30483bd53804-dirty`。当前公开 `vendor/oplus/kernel/prebuilt/vendorsetup.sh` 缺失，且公开 device 仓库最新仍为旧 16.0.2.400 设备同步。
  2. `init_boot.img` 是 2048 B 的 v0 空头（kernel/ramdisk 均为 0），不是有效 v4 init_boot；根因是预置 GKI ramdisk/header 参数未进入 `MKINITBOOTIMG_ARGS`，构建仍“成功”退出 0。
- 因此 **Task08 产物不能直接刷入当前官方 ColorOS16 设备**；继续不刷机。

### 下一步（Task10 建议，离线优先）

1. **修复厂商构建输入**：查找/取得 `vendor/oplus/kernel/prebuilt/vendorsetup.sh` 或等价厂商预置 EXT_MODULES/ramdisk 配置；确认公开 `android_kernel_oneplus_sm8550` 是否存在对应官方 16.0.3.500（或模块 vermagic `gdc4a4a133fda`）的更新源码/分支；若官方未公开，优先向 OnePlusOSS 反馈 issue 等待同步。
2. **补全模块构建并重对照**：纳入 `vendor/qcom/opensource` 的 camera/display/graphics/video/audio/wlan/dataipa/datarmnet 等外部模块；重新构建后要求官方 386 个 `.ko` 全部覆盖（或证明等价替代）、解释 147 个旧配置模块是否应 built-in/移除，并核对 vermagic/签名/模块加载清单与 `vendor_dlkm.img`。
3. **修复 init_boot 打包**：让 `GKI_RAMDISK_PREBUILT_BINARY`/预置 ramdisk 和 header v4 参数生效，生成与官方格式一致的 init_boot；验证 boot/vendor_boot/init_boot 的头、ramdisk、签名、AVB。
4. 只有上述通过并完成 KMI/真机启动/加密/恢复验证后，再讨论写入；当前任何真机写入都未授权。

## 6. 证据索引

- [module-symvers-compare.txt](task-09-evidence/module-symvers-compare.txt)
- [module-inventory-compare.txt](task-09-evidence/module-inventory-compare.txt)（包含 94 个官方独有与 147 个 Task08 独有模块完整列表）
- [official-vendor_dlkm-ls.txt](task-09-evidence/official-vendor_dlkm-ls.txt)、[official-vendor_dlkm-modules.load.txt](task-09-evidence/official-vendor_dlkm-modules.load.txt)
- [task08-outdist-ko.txt](task-09-evidence/task08-outdist-ko.txt)、[task08-vendor_dlkm.modules.load](task-09-evidence/task08-vendor_dlkm.modules.load)、[task08-modules.load](task-09-evidence/task08-modules.load)
- [vermagic-compare.txt](task-09-evidence/vermagic-compare.txt)
- [init-boot-analysis.txt](task-09-evidence/init-boot-analysis.txt)
- 前置：[Task08 报告](task-08-root-audit-and-full-lto-pgo.md)、[Task02 基线](task-02-kernel-baseline-build.md)、[Task03 报告](task-03-minimal-dmthin-bringup.md)
