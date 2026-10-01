# Windows 上从原始 APK 构建 R24 FIX5

本教程只使用仓库源码、两张附带封面、用户提供的原包/签名库，以及单独安装的工具链。不需要旧版本 APK、解包目录、历史生成 JSON、`.tools` 文件夹或其他维护者的 Python 环境。

## 1. 工具链

当前支持并验证的是 Windows x64。按 `config/requirements-build.txt` 安装 Python 包；其他平台尚未适配。

| 项目 | 验证版本 |
| --- | --- |
| Python x64 | 3.9.13（建议使用该版本复现） |
| Android NDK | 27.2.12479018 |
| Android SDK Build Tools | 34.0.0 |
| Android platform | android-34 |
| JDK | 17.0.10 |
| MinGW-w64 GCC | 15.2.0，x86_64-win32-seh，MinGW-Builds |
| Python 包 | requirements 中固定的 FlatBuffers、LIEF、Capstone、pyelftools、Pillow |

从 [Python](https://www.python.org/downloads/windows/)、[Android command-line tools](https://developer.android.com/studio#command-line-tools-only)、[JDK 17](https://adoptium.net/temurin/releases/?version=17) 和 [MinGW-Builds](https://github.com/niXman/mingw-builds-binaries/releases) 获取工具。工具不上传到本仓库。使用 SDK Manager 安装：

```powershell
& 'C:\Android\cmdline-tools\latest\bin\sdkmanager.bat' --sdk_root=C:\Android `
  'build-tools;34.0.0' 'platforms;android-34' 'ndk;27.2.12479018'
```

按 SDK 提示阅读和接受其许可。不要把示例路径原样当成实际安装路径。

## 2. Python 环境

```powershell
$OutputEncoding = [System.Text.UTF8Encoding]::new()
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new()
$env:PYTHONUTF8 = '1'
py -3.9 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r config/requirements-build.txt
```

不需要激活虚拟环境，直接调用 `.venv\Scripts\python.exe` 即可。

## 3. 输入与本地配置

1. 自行准备与[复现记录](REPRODUCTION.md)中 SHA-256 一致的原始 `saomd6.apk`。仅文件名相同不代表相同原包。
2. 推荐放到忽略的 `inputs/saomd6.apk`，也可以填写外部绝对路径。不要将本项目生成的 APK 当作原始输入。
3. 复制配置示例并填写本机路径：

```powershell
Copy-Item config/build.example.json config/local.json
```

`apk`、`ndk`、`sdk`、`jdk`、`gcc`、`keystore` 必须存在。`target` 保持 `phone`；`scout_banner` 指向仓库自带封面。相对路径按项目根目录解释。

`work` 和 `dist` 是两个互不包含的输出目录。首次生成必须使用空的 `work`；不同尝试可以分别填写 `build/attempt-02` 和 `dist/attempt-02`。工具拒绝覆盖已有最终 APK，也不会自动清空旧工作目录。

不要提交 `config/local.json` 或设置了真实凭据的脚本。可用 `SAOMD_CONFIG` 指定另一份本地配置的绝对路径。

## 4. 签名

原维护者的签名私钥不公开。已有自己的签名库时，在配置中指定其路径与 alias，继续使用对应密码。也可以创建自己的测试签名库，命令会在终端提示输入密码：

```powershell
New-Item -ItemType Directory -Force inputs | Out-Null
& 'C:\Java\jdk-17\bin\keytool.exe' -genkeypair -v `
  -keystore inputs/local-signing.p12 -storetype PKCS12 -alias saomd-local `
  -keyalg RSA -keysize 2048 -validity 10000
```

使用新库时将 `key_alias` 改为 `saomd-local`。本地会话设置配置中声明的两个环境变量，避免把明文密码粘进命令历史：

```powershell
$secret = Read-Host 'Keystore password' -AsSecureString
$env:SAOMD_STORE_PASSWORD = [System.Net.NetworkCredential]::new('', $secret).Password
# 常见 PKCS12 库的 key password 与 store password 相同；若不同则单独读取。
$env:SAOMD_KEY_PASSWORD = $env:SAOMD_STORE_PASSWORD
```

构建结束后可以清除本次环境变量：`Remove-Item Env:SAOMD_STORE_PASSWORD, Env:SAOMD_KEY_PASSWORD`。没有原签名身份就不能覆盖安装原维护者签名的应用；不要因此直接卸载含重要存档的旧应用。

Windows DPAPI 签名加载只用于原维护环境的可选本地配置；克隆者使用上述环境变量即可，不需要任何维护者密文文件。

## 5. 完整构建

```powershell
.\.venv\Scripts\python.exe -m tools.build.check_environment
.\.venv\Scripts\python.exe -m tools.build.run
```

完整链从原包提取合约和目录，生成 Castle、Scout、Slay 数据与 UI，编译 Java 和 ARM32/ARM64，重打包、对齐、签名并静态验证。成功输出到配置的 `dist`：

```text
saomd-castle-rebuild-r24-fix5.apk
```

原包为约 2.8 GB，编译会创建多份中间文件，建议至少预留 20 GB 可用磁盘空间。完整构建不要指向旧 R23/R24 生成目录。

可选分步命令：

```powershell
.\.venv\Scripts\python.exe -m tools.build.run --phase generate
.\.venv\Scripts\python.exe -m tools.build.run --phase package
```

generate 不调用签名，但当前预检仍要求配置的签名库文件存在。只有前一阶段成功，才使用同一 work 执行 package。不能把复用未知旧缓存的 package-only 结果称为干净复现。

## 6. 验证与报告

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m tools.build.test_native
```

主机回归须在完整生成之后运行，因为需要 generated 目录中的头文件和数据。报告位于 `<work>/reports/`，包含 `provenance.json`、`steps.json`、`package-validation.json`、ABI/Scout/Slay 校验及测试日志。错误日志会保留具体失败模块。

这些命令不会安装 APK、使用 ADB 或运行模拟器。手机验收仍需用户自行进行。与已发布 R24 FIX5 的内容比较及已知差异见[复现记录](REPRODUCTION.md)。

若本机另有参考 R24 FIX5 包，可比较解压内容（参考包只用于额外核对，不是构建输入）：

```powershell
.\.venv\Scripts\python.exe -m tools.build.compare_release `
  'D:\local-reference\saomd-castle-rebuild-r24-fix5.apk' `
  'dist/current/saomd-castle-rebuild-r24-fix5.apk' `
  --report build/current/reports/reference-comparison.json
```

默认排除 v1 签名条目，便于使用自己的签名；使用相同签名身份时增加 `--include-signatures`。所有游戏数据、图片、DEX 和原生库均按解压后的完整 SHA-256 比较，不使用 CRC 相同作为内容相同的最终依据。此检查不会比较 ZIP 时间戳、压缩表示及 ZIP 外的 v2/v3 签名块；签名有效性由打包检查单独验证。
