# Task 11：官方 ColorOS16 模块导入 CRC 对照（离线）

> 时间：2026-12-27（Asia/Shanghai）  
> **纯离线**：从官方 `C16.0.3.500` 固件包的 `vendor_dlkm.img` 提取全部 386 个 `.ko` 到 WSL；未访问或操作手机。  
> 关联：[Task09 KMI/打包审计](task-09-kmi-and-boot-chain-audit.md)、[Task10 Test1 排错](task-10-test1-boot-postmortem.md)。

## 1. 结论

- **Task08 Full LTO+PGO 内核在导入符号 CRC 层面对所有官方 ColorOS16 vendor 模块兼容：**
  - 官方 386 个 stock vendor 模块共 **23,993 条** `__versions` 导入记录；
  - 其中 **22,997 条**由内核 `Module.symvers` 导出，和 Task08 `Module.symvers` 的 CRC **全部一致，0 个不匹配**；
  - 其余 **996 条（568 个唯一符号）**是 vendor 模块之间的互相导入，全部由 stock vendor 模块自身的导出提供，不是内核 KMI 缺口；
  - **0 条导入既不在 Task08 symvers、也不在任何 stock vendor 模块导出中**。
- 因此：**如果保留官方 stock `vendor_dlkm`（以及 stock `vendor_boot`/`dtbo`/`init_boot`），只替换 boot 内核，现有官方模块不会因为 Task08 的 dm-thin/P2/P16/PGO 改动触发 CRC 不匹配。** 这把下一个真机测试的最小变量范围缩小为 `boot` 镜像本身（以及 bootloader/AVB/root 状态）。
- 这不等于“整个内核已验证”：仍缺真机启动、FBE/inline crypto 运行、模块实际加载、KMI 以外的行为/布局验证。此外，如果要构建可替换官方 `vendor_dlkm.img` 的完整自建模块包，Task09 的 94 个官方独有模块缺失/vermagic/device 源码不同问题仍然存在；当前最小测试路线应**保留 stock vendor_dlkm，不刷 Task08 的 vendor_dlkm**。

## 2. 方法

- 从 `F:\手机刷机库\PJA110_xigua\ColorOS_PJA110_16.0.3.500(CN01)\C16.0.3.500\images\vendor_dlkm.img`（171,933,696 bytes，ext4）用 `debugfs` 离线 dump 出 `/lib/modules` 下的全部 **386 个 `.ko`** 到 `/home/builder/stock-vendor-dlkm-extract/`。
- 脚本：[scripts/task-11-kmi-compare2.py](../scripts/task-11-kmi-compare2.py)：
  - 解析每个 kernel module 的 ELF64 section `__versions`（每条 64 字节：8 字节 CRC + 56 字节符号名）；
  - 从各 stock module 的 `.symtab` 提取 `__ksymtab_<symbol>` 导出符号；
  - 对照 Task08 `Module.symvers`（10,834 个导出符号、CRC）。
- 第一次简单逐条对 `Module.symvers` 的统计看到 996 条“missing”，进一步按 stock vendor module 自己的导出集合分类后确认这些全部是模块间导入（如 `gpr_send_pkt`、`wlfw_*`、`mmrm_*` 等；因为 Task08 没有编译缺失的 94 个官方模块，所以 Task08 的 output symvers 中没有它们，但 stock vendor 包内有提供者）。最终分类以修正版脚本为准。

## 3. 结果

证据：[task-11-official-module-kmi.txt](task-11-evidence/task-11-official-module-kmi.txt)、[kmi-summary.txt](task-11-evidence/kmi-summary.txt)。

| 指标 | 数值 |
| --- | ---: |
| 官方 stock vendor `.ko` 数 | 386 |
| Task08 `out/dist` `.ko` 数 | 439 |
| 同名交集 | 292 |
| Task08 `Module.symvers` 导出符号数 | 10,834 |
| stock 模块导入记录总数 | 23,993 |
| 由 Task08 内核导出且 CRC 一致 | **22,997** |
| CRC 不一致 | **0** |
| 由 stock vendor 模块互相解析（kernel `Module.symvers` 不含） | 996 条 / 568 个唯一符号 |
| 在 Task08 symvers 和 stock vendor 导出中都找不到 | **0** |
| 同名 292 个模块中 `__versions` section 字节完全相同 | 282 |
| `__versions` 不同的同名模块 | 8（均无同符号 CRC 不匹配） |
| `.modinfo` 差异（除去 `vermagic`、`scmversion`、`intree`） | 3 |

### 同名模块的 8 处 `__versions` 差异（不是 CRC 不一致）

`oplus_chg_v2.ko`、`oplus_data_module.ko`、`oplus_game_first.ko`、`oplus_network_linkpower_module.ko`、`oplus_networks_tuning.ko`、`oplus_qr_scan.ko`、`oplus_score.ko`、`oplus_vnet.ko`：这些 OPlus 模块在 Task08 构建中导入的符号集合与官方少/多了一些（例如 `kobject_uevent_env`、网络/延时工作队列函数等），但**两边共有的符号 CRC 全部相同，CRC mismatch=0**；反映的是 OPlus 外部模块构建配置差异，不是内核导出的符号 CRC 冲突。若要最终打包完全等价于官方的 vendor_dlkm，还需补回缺失的 94 个模块与匹配的 device 构建配置；但最小内核测试保留 stock vendor_dlkm 即可绕过这个构建缺口。

### `.modinfo` 差异（除版本串外仅 3 个）

- `oplus_chg.ko`：`srcversion` 不同；
- `oplus_network_linkpower_module.ko`：stock `depends` 含 `qmi_helpers`，Task08 构建为空，另有 `srcversion` 不同；
- `oplus_networks_tuning.ko`：stock `depends` 含 `oplus_data_module`，Task08 构建为空。

这些是同名模块构建配置/依赖差异，进一步支持“保留 stock vendor_dlkm 做最小内核测试”的思路。

## 4. 对下一步的影响与建议

1. **最小 Test1.1 测试组合**：仅使用修正后的 `boot-test1.1.img` 作为 boot 分区镜像；**不要刷 Task08 的 `vendor_dlkm.img`/`system_dlkm.img`/`init_boot.img`/`vendor_boot.img`**。保留官方 stock `vendor_dlkm`、`init_boot`（含用户 KSU patch）、`vendor_boot`、`dtbo`、`vbmeta`。KMI 导入 CRC 已验证匹配；boot 格式已在 Task10 修复为 192 MiB、`os_version=0x1a0001a2`、带 AVB footer（OPlus testkey）。
2. **真机测试仍受以下限制**：bootloader 必须 unlocked（orange）、Test1.1 用 testkey 而非 OEM key（是否被 OnePlus bootloader 接受未验证）；**不能再用 `fastboot boot`**，且这台是 VAB、`b` 槽不是回退系统，必须先确认官方完整包/恢复工具可用并保留 stock boot 备份。用户当前要求手机不操作，因此该步骤暂不执行。
3. **完整自建 vendor_dlkm 的路线**仍需要 Task09 的模块缺失/vermagic/device 源码问题解决；不过对于“Test1 最小内核”不再是必须条件。
4. **离线可继续**：可以在不刷机的前提下，进一步用 QEMU/主机或其他隔离方式验证 Task08 内核启动；或生成 Test1.1 的最终校验/交付清单，等待用户重新授权真机试验。

## 5. 证据

- [task-11-official-module-kmi.txt](task-11-evidence/task-11-official-module-kmi.txt)（完整分类明细）
- [kmi-summary.txt](task-11-evidence/kmi-summary.txt)
- 脚本：[task-11-kmi-compare2.py](../scripts/task-11-kmi-compare2.py)
- 前置：[Task10 Test1 排错与 Test1.1](task-10-test1-boot-postmortem.md)、[Task09 模块清单对照](task-09-kmi-and-boot-chain-audit.md)
