# Changelog

## v1.1.1

- 新增 `AGENTS.md` 上半部分：给「被用户叫来安装的 agent」的执行清单——场景判定、
  只读自检、上游地址识别、三条安装命令、config 改写规则、bridge 托管、验证标准、
  常见故障表、严禁项
- 发布包（tar.gz / zip）现在包含 `AGENTS.md` 与 `CONTRIBUTING.md`，
  解压后直接把目录丢给 Codex 说「按 AGENTS.md 装好」即可
- README / README.en 安装章节增加「交给 agent 安装」入口
- 文档明确 `UPSTREAM_BASE` 只填 scheme + host，config 里的路径必须原样保留
  （bridge 用 `UPSTREAM + req.url` 拼接，带路径会拼出重复前缀）

## v1.1.0

- **端口模式回归默认**：`patch_engine.py summary` 会撤销 4 项直连专用补丁
  （`reasoning-content` / `persist` / `persist-v2` / `header-toggle`），
  只保留 `expand-default` / `keep-reason` / `reasoning-standalone`，
  让 UI 回到原生 summary 渲染路径
- **从根因上修复多段问题**：直连模式"新一段顶掉上一段""完成后没有 Thought 头"
  不再靠叠加补丁去修，而是直接不破坏原生渲染逻辑
- 新增 `scripts/install-launcher.sh`：把 bridge 装成 Codex 生命周期托管
  - 端口空闲则拉起 bridge，再 `exec` 真正的 Codex，bridge 成为 Codex 的直接子进程
  - 用户级 `chatgpt.desktop` 覆盖菜单入口，不改系统文件
  - `setsid` 守护在所有 `ChatGPT` 进程退出后停桥，端口随 Codex 释放
  - `--uninstall` 一键还原
- 新增 `bridge/launch-codex.sh.in` 启动器模板
- `verify` 支持 `OFF` 状态（端口模式下四项显示"已撤销"而不是 MISS）
- **删除直连安装路径**：`patch_engine.py` 从 690 行收敛到单一职责，只保留
  `summary` / `verify` / `rollback` / `diagnose`；不再提供 `install`
- 删除 `bridge/codex-thinking-bridge.service`（旧常驻方案，与生命周期托管冲突）
- README / README.en 全面改写：端口模式为唯一支持模式

## v1.0.7

- 新增第八个补丁 `reasoning-header-toggle`：恢复完成态的 Thought 标题头与折叠菜单
  - `P` 恢复 `!S&&!!T`，完成态 header 挂 `externalDisclosure`，可点击
  - `F` 改为 `S?!!1:_`：流式恒展开，完成态跟随用户 toggle
  - `d` 恢复无条件 `_U`，完成态能拿到标题，header 才会渲染
  - 默认仍然展开，点一下收起、再点展开
- 前七项改为逐项幂等：支持从 v1.0.5 / v1.0.6 状态直接升级
- `verify` 增加 `reasoning-header-toggle` 检查项


## v1.0.6

- 新增第七个补丁 `reasoning-persist-v2`
  - reasoning 回合结束后始终归为 `keep`，不再退化成 `work` 被折叠
  - 不再进入可折叠的 disclosure 活动区
  - 忽略历史 turn 传入的默认折叠状态，只保留用户手动 toggle
  - 流式阶段直接显示原始 `content`，不再先经标题剥离
  - 修复“第二/第三段思考出现后前几段消失”和“回答完成后思考流消失”
- `verify` 增加 `reasoning-persist-v2` 检查项


## v1.0.5

- 新增第六个补丁 `reasoning-persist`：每段思考各自常驻展开，修复"新起一段就把上一段
  压成一行 / 刷新掉"的问题
  - 完成态不再退化成标题行，正文保持完整
  - 内容容器 `expanded` 恒为真
  - 渲染正文直接使用原始 `content`，不再剥离开头加粗标题
  - 活动组默认不自动折叠，手动折叠状态仍保留
- `verify` 增加 `reasoning-persist` 检查项


## v1.0.4

- 新增第五个补丁 `reasoning-content`：前端直接读取 reasoning 的原始 `content`，
  不再依赖 `summary`
- **直连模式**：不再需要本地 8787 代理，无需开机自启，重启电脑不受影响
- `bridge/` 降级为可选兼容后备，仅在客户端不转发 `item/reasoning/textDelta` 时使用
- `verify` 支持直连模式（`proxy-8787` 显示 `N/A direct mode`）
- 文档补充直连模式安装步骤与原理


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
