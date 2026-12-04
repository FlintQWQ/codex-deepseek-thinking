# Changelog

## v1.0.3

- 新增 [docs/compatibility.md](docs/compatibility.md)：协议判定公式、六类上游形式对照、
  模型兼容矩阵、三层渲染原理、5 分钟自测流程、适配器路线图
- README 增加兼容性摘要表，发布包内含 `docs/`


## v1.0.2

- 新增 Windows 支持（`install.ps1`，实验性）：管理员打补丁、进程占用检测
- 新增跨平台备份/状态目录（Windows 用 `%LOCALAPPDATA%`，macOS 用 `Application Support`）
- 新增 `scripts/bootstrap.py`，安装不再依赖 bash
- 新增 `scripts/build.sh` 一键打包
- 文档补充 Windows 安装章节与常见问题

## v1.0.1

- 补丁引擎支持跨平台路径探测（Linux / macOS / Windows）
- 自动解析 asar 头部，按语义锚点定位，不再依赖固定偏移
- 新增版本基线与升级检测

## v1.0.0

- 首个版本：四个等长补丁，让 DeepSeek 原始思考在 Codex 对话流中常驻显示
  - 默认展开
  - 不限高度
  - 完成后不折叠
  - reasoning 作为独立项渲染
- `bridge/`：把 `reasoning_text.*` 复制为 `reasoning_summary_*`
- 幂等安装、自动备份、写入校验、一键回滚
