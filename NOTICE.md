# 来源与许可说明

本仓库是非官方离线修复工程，与原游戏的开发商、发行商和其他权利人没有隶属或背书关系。

## 来源

- 基础输入是用户自行准备的《Sword Art Online: Memory Defrag》离线版 `saomd6.apk`。该离线版包含前序维护者的成果；其作者及具体许可尚未由本发布仓库完整核实，不宣称已获得原游戏或前序离线版的再分发授权。
- 维护实现来自 Apricath 的本地 SaveSAOMD 工程，R24 FIX5 提交 `4061995`，文档收口 `6254f73`。公开快照附有为干净构建所需的配置、依赖和验证修正；见复现记录。
- `src/assets/slay-the-castle/banner.png` 和 `src/assets/scout/os-cover.png` 是维护过程中用户提供/指定的两张封面，本次经仓库维护者允许纳入构建。该允许不代表维护者拥有其中所有第三方图像元素的版权，也不构成第三方素材的额外授权。
- 原游戏程序、图片、音乐、角色、商标及其他受保护内容的权利归各自权利人所有。本仓库不附带原始 APK 或批量提取的游戏资源。

本仓库目前没有为所有代码和素材统一授予开源许可证。公开可读不等于获得任意使用、修改或再分发许可；具体权限应按对应内容的实际来源确认。第三方依赖仍按各自许可证使用。

## 外部依赖（不随仓库分发）

| 依赖 | 上游 | 许可证信息 |
| --- | --- | --- |
| FlatBuffers | https://github.com/google/flatbuffers | Apache-2.0 |
| LIEF | https://github.com/lief-project/LIEF | Apache-2.0 |
| Capstone | https://github.com/capstone-engine/capstone | BSD 授权，保留上游许可证说明 |
| pyelftools | https://github.com/eliben/pyelftools | Public domain / 上游 LICENSE |
| Pillow | https://github.com/python-pillow/Pillow | HPND / 上游 LICENSE |

Android SDK/NDK、JDK、MinGW 和 Python 由使用者另行安装，遵守各自条款。来源、署名或许可问题请通过本仓库 Issue 联系维护者。
