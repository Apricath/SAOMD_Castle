# SAOMD Castle — R24 FIX5

在用户自行准备的 `saomd6.apk` 上构建 **R24 FIX5 真机版**。包含 Castle 离线修复、离线 Scout，以及 30 层 Slay the Castle。新增模式和重建敌人配置不是对停服前服务器数据的完整恢复。

本仓库是维护工程的独立发布快照；基线来自本地开发提交 `6254f73`（实际 FIX5 实现 `4061995`）。不导入此前含本地配置和旧签名口令的开发历史。

## 内容

- `src/native/`、`src/java/`：补丁与离线逻辑。
- `tools/build/`、`tools/analysis/`：项目自写的生成、编译、打包、校验脚本。
- `tests/`：主机回归和配置测试。
- `config/`：依赖锁定及无凭据配置示例。
- `src/assets/`：复现所必需且获维护者允许上传的两张自定义封面。

**不包含原始/修改后的 APK、SDK、NDK、JDK、编译器、Python 环境、签名私钥、存档或旧生成缓存。**“tools”目录是本项目源代码，不是外部工具链本体。

## 构建

参见 [Windows 构建教程](docs/BUILD.md)。推荐流程：准备工具链和原包 → 创建独立 Python 环境 → 配置输入和签名 → 完整生成/编译/签名 → 主机与静态验证。

```powershell
git clone https://github.com/Apricath/SAOMD_Castle.git
cd SAOMD_Castle
py -3.9 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r config/requirements-build.txt
Copy-Item config/build.example.json config/local.json
# 按教程修改本机路径并在本地设置签名凭据。
.\.venv\Scripts\python.exe -m tools.build.check_environment
.\.venv\Scripts\python.exe -m tools.build.run
.\.venv\Scripts\python.exe -m tools.build.test_native
```

编译脚本不启动模拟器、不使用 ADB、不安装 APK。主机检查通过不等于手机玩法全部通过。

## 验证结果与复现边界

2026-10-01 已从空生成目录完成构建：与 R24 FIX5 最终真机参考包的 **42,668 个解压条目全部 SHA-256 一致**。双 ABI、主机与静态验证通过；本轮没有进行手机或模拟器游玩验收。

- 使用同一原包、封面及锁定依赖，目标是重建 R24 FIX5 的游戏数据、UI 和补丁行为。
- 签名库不公开。你可以使用自己的签名生成安装包，但不能覆盖安装由其他私钥签名的旧版；不要为此贸然删除现有存档。
- Git commit、编译路径、签名和 ZIP 元数据可能使 APK 整包哈希不同。验证以输入哈希、解压条目和原生代码/数据对照为准，不承诺任何机器生成逐字节相同的签名包。
- 详见 [复现验证记录](docs/REPRODUCTION.md)、[R24 FIX5 范围](docs/R24-FIX5.md)和[来源与许可说明](NOTICE.md)。
