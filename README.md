# Alma Session Hub 0.1.1

在 Alma 输入框下方打开「会话中心」，按项目、Agent、标题或 ID 查找本机对话。同一个 Alma Thread 下的 ACP 分段可以展开查看。单独启动的任务保留自己的入口，即使在同一个目录工作。

## 安装

适用于 macOS、使用默认配置目录的 Alma Desktop，以及可运行的 `/usr/bin/python3` 3.9 或更高版本。解压后在本目录执行

```sh
/usr/bin/python3 -B install.py install
```

重启 Alma 后在 Settings → Plugins 检查 Alma Session Hub 是否已启用。安装会把插件和 Skill 放入 `~/.config/alma/plugins/alma-session-hub` 和 `~/.config/alma/skills/alma-session-hub`。安装器不会启用插件、重启应用或改动已有的同名分叉。重复安装同一版本无需覆盖。

从 v0.1.0 升级时，先用旧版安装器卸载原版，再运行新版安装器。

如需卸载，保留解压包，在原目录执行以下命令，之后重启 Alma。遇到被编辑的文件时安装器会停止，以便保留修改。

```sh
/usr/bin/python3 -B install.py uninstall
```

## 查找与接续

- 面板按更新时间排序。主列表每页先显示 60 条，可逐步加载至 2,000 条。更大的列表请先筛选。查询按连续字符串匹配，可直接粘贴完整分段 ID。
- Alma 的「回到聊天」会先核实该 Thread 仍在本机。展开原生分段可看各 Agent 的时间和归档状态。悬停短 ID 可看完整 ID 和上一分段。「最近创建」只表示同一 Agent 的分段顺序。
- 对可识别的未归档 CLI 记录，可复制恢复指令。在原工作目录核对项目、账号和 Worktree 后再使用。其他记录可复制 ID。插件不执行指令，不代发消息。
- 在聊天里试试“帮我找一下示例项目里的 Codex 会话”。Skill 引导调用只读 find 工具，最多返回 8 个候选。没有正文搜索，也不会将外部会话导入 Alma 记忆。

## 项目归属

自动读取本机已有的部分项目登记。要把多个目录或 Worktree 归到同一项目，按 `projects.example.json` 建立 `~/.config/alma-session-hub/projects.json`。使用稳定的自定义 ID，填入实际目录与各客户端 ID，删除不需要的示例项。修改后在面板刷新即可。

明确绑定优先。没有绑定时尝试匹配最具体的目录。多个候选无法区分时保留未归属或独立的原生工作区。目录匹配只用于项目归类，不能单凭目录合并对话。插件不会创建原生项目、移动文件或管理 Git 分支。

## 数据边界

按需读取 Alma、Codex、Antigravity Desktop / CLI 和 Claude Code / Gateway 的本地记录。部分客户端需要读取第一条用户消息或分支消息来核对归属。界面和工具只返回筛选后的元数据，不导出正文。项目名、标题与 ID 仍可能含私人信息。每次使用聊天工具都需要在本机确认。确认后，候选元数据会进入当前模型上下文。详见[隐私说明](PRIVACY.md)。

插件使用本机 Python 读取数据，只有点击「回到聊天」时才向 Alma 的回环地址请求导航。无遥测、后台轮询、下载依赖、自动归档或模型请求。无需私人归档系统。其他会话管理插件若已启用，可能会出现多个入口。

这是独立预览版。客户端数据库结构变化、非默认数据目录、不可读日志、缺少可靠关联证据都可能导致遗漏。隐身、回收站、远端及定时 Alma 聊天不列入正常入口。原生子任务与主对话数量的口径不同。首次使用建议用一个已知 ID 验证。

## 测试

```sh
/usr/bin/python3 -B -m unittest discover -s tests
node --test tests/*.mjs
```

测试使用合成数据和模拟的 Alma 接口。项目映射、分支核验、插件消息、安装与卸载均可离线验证。

## 许可

自 v0.1.1 起，本项目采用 [MIT + NO CLAUDE License（MITNC-1.0）](LICENSE)，标识为 `LicenseRef-MITNC-1.0`。

这是源码可见许可。第 2 条规定了对 Anthropic 及相关主体的排除范围，独立用户选择工具的条件见第 2(c) 条。插件仍支持管理 Claude 会话。再分发时请保留完整许可证。

v0.1.0 发布时采用 MIT 许可。
