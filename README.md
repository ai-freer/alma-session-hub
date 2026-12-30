# Alma Session Hub

**简体中文** · [English](README.en.md)　｜　[让 Alma 安装](#install-with-alma) · [下载 v0.1.1](https://github.com/ai-freer/alma-session-hub/releases/download/v0.1.1/Alma-Session-Hub-0.1.1.zip) · [隐私说明](PRIVACY.md)

还记得项目名，却忘了上次在哪个客户端聊的？打开 Alma 的「会话中心」，就能一起查找这台 Mac 上的 **Alma、Codex、Antigravity 和 Claude** 会话。

同一条 Alma 聊天可能先后用过几个 Agent，甚至在同一个 Agent 里留下多条记录。Session Hub 把能确认归属的记录折叠到原聊天里。即使工作目录相同，单独启动的任务也各有自己的入口。

![左图展示 Trail Atlas 项目的四端会话。右图搜索“离线”后展开 Alma 聊天，显示三个分段和一条独立的 Codex 任务。](docs/images/trail-atlas-zh.png)

*用 v0.1.1 的实际面板和虚构数据渲染。图中的项目与会话仅供演示。*

<a id="install-with-alma" name="install-with-alma"></a>

## 让 Alma 安装

适用于 **macOS 上使用默认配置目录的 Alma Desktop**，需要可运行的 `/usr/bin/python3` 3.9 或更高版本。把下面整段发给 Alma 或能操作这台 Mac 的本地 Agent。

```text
请在这台 Mac 上为当前用户安装 Alma Session Hub v0.1.1 的插件和 Skill。
先检查 Alma Desktop 使用默认配置目录，且 /usr/bin/python3 版本至少为 3.9。
将以下安装包下载到新的临时目录，先核对 SHA-256，再解压。
https://github.com/ai-freer/alma-session-hub/releases/download/v0.1.1/Alma-Session-Hub-0.1.1.zip
SHA-256  533aefd3aaef287a506bab77178a2b90fd49a362ea49de597755f8f16db7fcfe
阅读包内的 PRIVACY.md 和 install.py。检查不通过、已有版本不同或文件有改动时，停下并告诉我原因。
进入解压出的 alma-session-hub 目录，执行 /usr/bin/python3 -B install.py install。
对照安装包核验插件和 Skill 的文件，报告安装路径、版本及如何启用。保留安装包供卸载。
不要使用 sudo、覆盖文件、重启 Alma、读取我的聊天记录或启动其他 Agent。
```

**安装后**，等当前任务结束再重启 Alma。在 Settings → Plugins 确认 **Alma Session Hub** 已启用，点击输入框下方的「会话中心」。用一个已知的标题或完整会话 ID 试搜，确认能找到原记录。

## 试着找回一条会话

以图里的 Trail Atlas 为例，选中项目，搜索「离线」。两条结果说的是不同的事。

- **想接着聊路线规划**，点「山脊路线的离线地图」旁的「回到聊天」。插件会先检查原聊天是否还在本机。展开「3 个分段」可以看到 Codex 和 AGY 的记录，包括已归档的那一条。
- **想继续修下载重试**，找到单独列出的 Codex 任务，点「复制恢复指令」。核对账号和 Git Worktree 后，在原项目目录手动执行。只有能识别的未归档 CLI 会话才提供指令，其他记录可复制 ID。

也可以直接问 Alma。把示例项目换成你的项目名。

```text
用 Alma Session Hub 找出 Trail Atlas 里和 Codex 有关的会话。
列出标题和最近更新时间。如果属于 Alma 聊天，给我原聊天链接。只查找，不启动 Agent。
```

每次通过聊天检索时，插件会先显示检索词和范围。取消、关闭或宿主不支持确认框时，工具会停止。确认后，`find` 会向当前模型返回匹配总数和最多 8 条候选的元数据。**只想在本机查看，就用面板。**

### 搜索与分段

- 按标题、项目名或 ID 中的连续文字搜索，支持粘贴完整分段 ID。搜索范围不含对话正文。按 Agent 筛选也能找到包含该 Agent 分段的 Alma 聊天。
- 列表按最近更新时间排序，先显示 60 条，可逐步加载到 2,000 条。结果更多时请缩小范围。
- 鼠标停在短 ID 上可看完整 ID 和上一分段 ID（如有）。「最近创建」按同一 Agent 的创建时间标记，能否恢复取决于原生客户端。

## 把多个目录归到同一项目

一般可以直接使用本机已有的项目登记。若源码、笔记和 Worktree 分处不同目录，可参考[完整示例](projects.example.json)，在 `~/.config/alma-session-hub/projects.json` 中配置或追加项目。保留已有条目，修改后点「刷新」。

```json
{
  "projects": [
    {
      "id": "trail-atlas",
      "name": "Trail Atlas",
      "roots": ["~/Projects/trail-atlas", "~/Worktrees/atlas-offline"]
    }
  ]
}
```

使用稳定的自定义 ID。多个项目共用目录时，可用示例中的 `bindings` 指定各客户端的项目或工作区 ID。插件优先采用明确绑定，再查找匹配的最具体目录。仍有歧义时，记录会保留在原生工作区或列为「未归属」。目录匹配只影响归类，不合并聊天，不移动文件，也不改动 Git 分支。

## 手动安装、升级与卸载

从 [v0.1.1 发布页](https://github.com/ai-freer/alma-session-hub/releases/tag/v0.1.1) 下载 `Alma-Session-Hub-0.1.1.zip`，核对上方的 SHA-256。解压后进入 `alma-session-hub` 目录，执行以下命令。

```sh
/usr/bin/python3 -B install.py install
```

安装器将文件放到以下两个目录，不会自动启用插件或重启 Alma。

- 插件　`~/.config/alma/plugins/alma-session-hub/`
- Skill　`~/.config/alma/skills/alma-session-hub/`

同版文件一致时可重复安装。从 v0.1.0 升级，先用旧版安装器卸载，再安装新版。卸载时，在对应版本的解压目录执行以下命令，然后重启 Alma。遇到本地改动时，安装器会停止并保留文件。

```sh
/usr/bin/python3 -B install.py uninstall
```

## 数据与限制

面板按需读取 Alma、Codex、Antigravity Desktop / CLI 和 Claude Code / Gateway 的本地记录。为确认归属，插件可能在内存中读取首条用户消息或分支消息。面板和工具只返回元数据。标题、项目名和 ID 仍可能包含私人信息。输入聊天框的内容和你同意返回的结果由当前模型服务商处理。复制的内容会进入系统剪贴板，可能随系统设置同步到其他设备。详见[隐私说明](PRIVACY.md)。

插件只在点击「回到聊天」时向本机 Alma 服务请求跳转。它不主动调用模型，不上传记录，不把外部对话导入 Alma 记忆，也不自动归档、执行恢复指令或代发消息。无遥测、后台轮询或额外依赖下载。

预览版可能因客户端改动、非默认目录、日志不可读或关联证据不足而漏列记录。隐身、回收站、远端和定时 Alma 聊天不列入常规列表。原生子任务数和主会话数可能不同。其他会话管理插件也可能提供额外入口。

## 测试

在项目根目录用 Python 和 Node.js 运行离线测试。测试使用虚构数据和模拟的 Alma 接口。

```sh
/usr/bin/python3 -B -m unittest discover -s tests
node --test tests/*.mjs
```

## 许可

自 v0.1.1 起采用 [MIT + NO CLAUDE License（MITNC-1.0）](LICENSE)，标识为 `LicenseRef-MITNC-1.0`。这是源码可见许可。第 2 条列出对 Anthropic 及相关主体的限制，独立用户选择工具的条件见第 2(c) 条。插件仍支持管理 Claude 会话。再分发时请保留完整许可证。v0.1.0 发布时采用 MIT 许可。
