# 研究进度日志

> 约定：只追加已实际发生的事实；明确区分静态阅读、编译、隔离运行与真机验证。日期为 Asia/Shanghai（UTC+8）。

## 2026-12-23 — 研究仓库建立，Task 00 / Task 01 归档

**状态：** Task 00 可行性桌面研究完成；Task 01 内核补丁静态兼容性审计完成。未进行编译或真机操作。

**仓库：** 公开研究仓库 <https://github.com/K3huazhi/oneplus-ace2pro-multiboot-research> 已建立；初始提交 `1e7bc98c870eeff07148d39db333ac29027f6848` 推送至 `main`。

### 已完成

1. 完成 [OnePlus Ace 2 Pro 双安卓多系统可行性研究](reports/task-00-feasibility.md)：设备/内核/ROM 生态画像、参考项目证据边界、关键门槛与分阶段路线。
2. 完成 [Task 01：内核补丁静态兼容性审计](reports/task-01-kernel-patch-audit.md)：
   - 固定参考项目 `ab54658943cc2153807545f6e788fd965a045b94`、参考实现 `7851c7398247550e952bc250b914abd60b83215f`。
   - 固定 OnePlus 公共内核提交 `f73647f94c84f5eabcaa00500594e152a29a4d38`（Linux 5.15.180，分支 `oneplus/sm8550_b_16.0.0_ace_2_pro`）；辅助读取设备配置提交 `30483bd5380464b2fcdec9d5002ba4e4086620a0`。
   - 读取参考项目全部 11 个内核补丁（`kernel/patches/` 8 个 + `devices/xiaomi/dada/kernel/` 3 个），11 个补丁 SHA-256 逐一与 `device.json` 核对匹配。
   - 阅读参考 `ARCHITECTURE.md`、`PORTING.md`、`storage-protection.md`、`VERIFICATION.md` 及 `README.md`。
   - 阅读目标 `drivers/md/dm-thin.c`、`dm-thin-metadata.c`、`persistent-data/dm-transaction-manager.c`、`dm-table.c`、`dm-core.h`、`include/linux/device-mapper.h`、`fs/f2fs/` 相关文件、Kconfig/Makefile 和 GKI 配置片段。
   - 对通用补丁做只读 `git apply --check` 辅助比对，并在临时一次性副本统计 hunk 失配；没有写入参考仓库或 OnePlus 源码树。
   - 形成 A/B/C/D 分类：A = P2-0001、P16-0002、P16-0004；B = P16-0005；C = P16-0006、P16-0007、P16-0008；D = P1-0001、P10-0002、P16-0001、P16-0003。
   - 结论：严格最小内核动作是启用 `CONFIG_DM_THIN_PROVISIONING`；正常 FBE/wrapped-key 路径需加 P2-0001；P16-0002 应尽早加入；P16-0005 是容量反馈、非首次挂载前提；0006～0008 为未验收的容量保护实验，第一阶段不启用。

### 验证范围

- **已做：** 固定提交下的文本/源码静态分析；补丁清单完整性及 SHA-256 校验；URL 可达性检查。
- **未做：** 未编译内核或模块；未链接、未加载；未运行任何 F2FS/dm-thin/inline crypto 测试；未连接、读取或操作任何真机；未写入 GPT/userdata；未修改任何参考仓库或 OnePlus 官方仓库。

### 仍未解决

- 目标最终内核 `.config` 是否在某些私有片段中启用 dm-thin（公开片段未见启用，不可绝对断言出厂内核）。
- P2-0001 在目标 OnePlus UFS/FBE wrapped-key 环境下的真实 inline crypto 行为（需区分软件 fallback）。
- P16-0005 的 F2FS 5.15 适配细节、DM 内部接口并发语义及完整编译结果。
- P16-0004 的 metadata reserve 数值需按 OnePlus 池几何重算，不能照搬 32 MiB/440 GiB 参考配置。
- 真机 Bootloader 解锁资格、真实 GPT、恢复能力、Virtual A/B 与凭据隔离均仍需单独审计。

### 下一步

Task 02 及之后均**未开始**。若继续，先做未修改 5.15.180 内核的独立基线构建/配置验证，再考虑小范围适配 A 类补丁；详见 [STATUS.md](STATUS.md) 与 Task 01 报告第 8 节。本记录不构成启动第二阶段或真机操作的授权。
