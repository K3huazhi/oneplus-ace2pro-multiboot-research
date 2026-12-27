# Task 10：Test1 启动失败排错与 boot 镜像重打包

> 时间：2026-12-26／整理于 2026-12-27（Asia/Shanghai）  
> 设备：用户已恢复官方 ColorOS16；**本 Task 不再操作手机，以下均为离线分析/打包。**  
> 关联：[Task08](task-08-root-audit-and-full-lto-pgo.md)、[Task09](task-09-kmi-and-boot-chain-audit.md)。

## 1. 结论摘要

1. **Test1 原始 `boot-test1.img` 不是完整的官方格式 boot 分区镜像。** 它只有 54,329,344 B，header `os_version=0`，末尾没有 AVB footer；官方 `boot.img` 是 201,326,592 B，`os_version=0x1a0001a2`，末尾带 `AVBf` footer（OEM `SHA256_RSA4096`，公钥 SHA-1 `30e0d4…`）。这可以解释为什么 `fastboot boot` 在启动阶段失败；**没有拿到内核 panic 日志，因此不能断定失败发生在内核代码内**。
2. **这台机是 Virtual A/B，`b` 槽不是可回退系统。** `fastboot boot` 失败后 `current-slot` 从 `a` 变成 `b`；随后 `fastboot --set-active=a` 与单分区恢复（只刷 `boot_a`+`init_boot_a`）没有把系统恢复，最后用户用官方完整包恢复成功。**只刷两个分区不足，根因可能是槽位/AVB 元数据或 root 补丁组合；离线无法进一步确认。**
3. **已离线生成修正版 `boot-test1.1.img`**：按官方 stock boot 的布局重打内核，保留 
   - header v4、`header_size=1584`、`kernel_size=54,323,712`、`os_version=0x1a0001a2`、空 cmdline、空 ramdisk；
   - 201,326,592 B 分区大小，末尾正确位置带 AVB hash footer；
   - AVB footer 使用 OPlus 仓库的 **testkey_rsa2048**（SHA-256 RSA2048，公钥 SHA-1 `cdbb77…`），**不是 OEM 私钥**；在解锁/orange bootloader 上才可能被接受，未在设备上验证。
4. **不再建议用 `fastboot boot` 做这台的任何测试。** 下次如需测试，必须先把官方完整恢复方式准备好，并且保留用户明确授权；由于这台是 VAB 且 `fastboot boot` 已造成槽位切换/诊断模式，后续测试应先在可完全恢复的策略下进行，而不是临时 boot。

## 2. 事故时间线（仅记录已知事实）

1. Task08 Full LTO+PGO 构建成功（Image 54,323,712 B，SHA-256 `9ba13c8b…`），`boot.img` 大小 54,329,344 B，SHA-256 `97e6c874…`。
2. 在设备已 root/官方 ColorOS16、槽位 `a` 的情况下执行 `adb reboot bootloader`；fastboot 确认 `unlocked: yes`。
3. 执行 `fastboot boot boot-test1.img`：host 看到 `Sending 'boot.img' (53056 KB) OKAY [1.128s]`，随后 `Booting FAILED (Status read failed (Too many links))`。**这是临时启动命令，不是 `fastboot flash`。**
4. 之后设备无 ADB/fastboot，Windows 显示 **Qualcomm HS-USB Diagnostics 900E (COM16)**；再次进入 fastboot 时 `getvar current-slot` 为 **`b`**（原先为 a）。
5. 第一次 `fastboot --set-active=a` 后，`getvar current-slot` 为 a；执行一次 `fastboot reboot` 后仍回到诊断模式。再次进入 fastboot 后设置 active a，并执行：
   - `fastboot flash boot_a` ← 官方 `C16.0.3.500\images\boot.img`（成功状态 OKAY）
   - `fastboot flash init_boot_a` ← `kernelsu_patched_20251231_160832.img`（成功状态 OKAY）
   - `fastboot getvar current-slot` → a；`fastboot reboot` 后仍进入诊断模式。
6. 用户随后自行用官方完整包恢复系统；之后明确要求不再操作手机，转入离线排错。

### 我的操作边界与失误

- **已确认的 flash 写入只有**恢复时的 `boot_a`、`init_boot_a` 两个分区；`fastboot --set-active` 写槽位状态。
- 没有直接执行 `fastboot flash` 写 `vbmeta`、`vendor_boot`、`dtbo`、`super`、`system`、`vendor_dlkm`、`userdata`、`metadata`、`boot_b`；但**无法证明**失败的 `fastboot boot` 过程没有改动 bootloader 槽状态或启动相关元数据（它确实把 current-slot 变成了 b）。
- **我没有在测试前保存 raw `boot_a`/`init_boot_a` 备份**，只记录了哈希；`fastboot fetch` 不被设备支持。之后用官方包恢复是补救，不能算事先备份。这是本次最大的流程错误。

## 3. 离线镜像对比

证据：[boot-image-format-compare.txt](task-10-evidence/boot-image-format-compare.txt)。

| 项目 | 官方 stock `boot.img` | Test1 原版 `boot-test1.img` | 修正版 `boot-test1.1.img` |
| --- | --- | --- | --- |
| 文件大小 | **201,326,592 B**（完整 boot 分区） | 54,329,344 B | **201,326,592 B** |
| SHA-256 | `a0128b0c067453151b9672c5fbacc92cf910c3e1f3c91155e7d219fb9acdfa17` | `97e6c8745f45cc5be686083979ca72f91cd67efa9d273573f6de85ac07fea27b` | `023c024f6fca3a8f89abef78e49851ddbbea9ca67c22f3cb15da013e4cfee47f` |
| `kernel_size` | 54,123,008 | 54,323,712（Task08 Image） | 54,323,712（Task08 Image） |
| `ramdisk_size` | 0 | 0 | 0 |
| `os_version` | **0x1a0001a2** | **0x0** | **0x1a0001a2** |
| header version / size | 4 / 1584 | 4 / 1584 | 4 / 1584 |
| cmdline | 空 | 空 | 空 |
| AVB footer | 有：offset 201,326,528；`SHA256_RSA4096`；OEM key sha1 `30e0d4…`；original image size 54,128,640 | **无** | 有：offset 201,326,528；`SHA256_RSA2048`；OPlus repo testkey sha1 `cdbb77…`；original image size 54,329,344 |

- 官方 stock boot 与修正版逐一比较 1584 字节 header，只有 **offset 9、10（kernel_size）** 不同；`os_version`、cmdline、header size/version 等均一致。
- 官方 stock boot 的 footer：`Hash descriptor: Image Size 54,128,640, Hash Algorithm sha256, Partition Name boot, Salt feb1474c…, Digest f146d844…`；props `com.android.build.boot.os_version=13`、fingerprint `qti/kalama/kalama:13/TP1A.220905.001/1769691089817:user/release-keys`、security_patch `2026-02-01`。
- 官方 `vbmeta.img` 显示 chain partition `boot`（rollback idx 4）和 `vendor_boot`、`dtbo`、`recovery`、`vbmeta_system`、`vbmeta_vendor` 的 chain descriptors；OEM boot key sha1 `30e0d4…`。修正版使用仓库测试 key，`vbmeta` 的 chain key 校验不会通过；**unlocked/orange 可能允许启动，但这是待验证假设，不是保证。**
- `init_boot`：官方 vbmeta 直接包含 init_boot hash descriptor（Image Size 2,338,816；Digest c2651c…）；KSU 修补版 init_boot 文件仍有 footer（Algorithm NONE），保持旧 salt/digest，说明 KSU patch 会改变 init_boot 数据但沿用旧 AVB 元数据。之前设备能以此 root 启动，说明 orange/unlocked 状态下该 digest 不匹配不一定阻止启动；但仍应视为有风险。

## 4. 构建系统原因与修复方式

- `kernel_platform/build/kernel/build_utils.sh` 的 boot 流程只在 `AVB_BOOT_PARTITION_SIZE`、`AVB_BOOT_KEY`、`AVB_BOOT_ALGORITHM` 等变量存在时调用 `avbtool add_hash_footer`；`os_version`/patch 由 `MKBOOTIMG_EXTRA_ARGS` 等传入。Task08 使用的公开构建入口没有带入这些厂商参数（与缺失 `vendor/oplus/kernel/prebuilt/vendorsetup.sh`、device 构建配置不完整相符），所以只得到未填充、未签名的 54 MB boot。
- 仓库本来有 `kernel_platform/oplus/build/oplus_build_repack_bootimg.sh`：从官方 boot 解包出 MKBOOTIMG 参数（含 `--os_version 13.0.0 --os_patch_level 2026-02`），套用新 kernel 后，再用 `tools/mkbootimg/tests/data/testkey_rsa2048.pem` 和 `--partition_size 201326592` 添加 AVB footer。它是正确方向的厂商修复工具。
- 但直接运行该脚本得到 `--cmdline ''` 被 shell 当作字面两个单引号（header offset44–45 出现 `0x27 0x27`），因此我没有直接采用该含 bug 的输出；最终做法是对原 Task08 boot 补齐 **仅 os_version**，再用同仓库同一测试 key 与同一分区参数 `avbtool add_hash_footer`，得到上面 `boot-test1.1.img`（cmdline 保持空）。

## 5. 下一步（用户已要求“手机你别管了”）

本轮起不再操作手机。后续建议按以下顺序进行，任何真机步骤都须另行获授权：

1. **保留并发布 Test1.1 成品信息**：本地 `test1/boot-test1.1.img`（SHA-256 `023c024f…`）可作下一候选；它尚未真机测试，不能直接称为可启动。
2. **离线继续检查 KMI/模块**：本次失败发生在 boot 格式/启动链层，不足以判断 Task08 内核本身是否与 stock vendor 模块兼容；应先解决 Task09 的缺失 94 模块、147 多余模块、vermagic 不一致，以及 `init_boot` KSU/AVB 状态。
3. **真机实验的最低安全条件**（未来，不是现在）：
   - 不要再用 `fastboot boot`；只在确认可直接用官方完整包恢复的前提下，按完整分区镜像写入并保留可回滚的官方 `boot.img`/flash 工具；
   - 保证活动槽 A（VAB，B 不是回退系统）；
   - 测试前明确记录官方 stock boot/init/vbmeta 哈希，并确保无需依赖临时启动；
   - 优先验证官方完整 stock 恢复后本机能够再次启动（用户已做到），然后再做单变量 boot 测试。
4. **继续排查厂商构建输入**：获取 `vendorsetup.sh`/匹配 device 源码，重新 Full LTO+PGO 构建并生成 vendor_dlkm/init_boot 全量验证；在这之前不应把 Test1.1 或 Task08 模块镜像用于日常机。

## 6. 证据索引

- [Task10 boot 镜像对比](task-10-evidence/boot-image-format-compare.txt)
- [Test1.1 SHA-256](task-10-evidence/test1.1-SHA256.txt)
- 本地成品：`C:\Users\K3hua\Documents\项目\OpenWsa\test1\boot-test1.1.img`
- 原始失败候选：`test1\boot-test1.img`（54,329,344 B，无 footer/os_version=0）
- [Task09 KMI/打包审计](task-09-kmi-and-boot-chain-audit.md)、[Task08 Full LTO+PGO 构建](task-08-root-audit-and-full-lto-pgo.md)
