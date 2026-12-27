<p align="center">
  <img alt="MuseVideo2API · 从一帧画面，到一段镜头" src="docs/cover.png" width="100%">
</p>

<h1 align="center">MuseVideo2API</h1>
<p align="center"><strong>在浏览器里编排参考素材、生成短片，也能用本机 API 把同一套流程接入脚本。</strong></p>
<p align="center">
  <a href="https://github.com/yehaiya520/MuseVideo2API/releases/latest">最新发布</a> ·
  <a href="#快速开始">快速开始</a> ·
  <a href="docs/API.md">API 示例</a> ·
  <a href="docs/GUIDE.md">使用手册</a> ·
  <a href="https://github.com/yehaiya520/MuseVideo2API/issues">反馈问题</a>
</p>

把一张插画拖进工作台，选择「首帧驱动」，再写下镜头如何运动。生成期间可以切换到其他页面，回来后继续查看同一条任务。完成的作品保存在本机，还能直接作为下一个镜头的参考。

![创作工作台，左侧编排素材和提示词，右侧预览画面及最近作品](docs/studio.png)

> **适用环境**　Windows 10 / 11 x64 · Python 3.12 · Chrome 或 Edge<br>
> **使用成本**　工作台源码免费开放。生成在 Muse 云端完成，需要自己的可用账号，受账号额度和服务规则约束。本项目为非官方客户端。

## 快速开始

1. 安装 [Python 3.12 x64](https://www.python.org/downloads/windows/)，保留 Python Launcher。准备好 Chrome 或 Edge。
2. [下载源码 ZIP](https://github.com/yehaiya520/MuseVideo2API/archive/refs/tags/v2.1.1.zip)，解压到可写的短路径，例如 `D:\Apps\MuseVideo2API`。
3. 双击 **Start.cmd**。首次启动会创建独立环境、安装依赖、校验生成服务，并自动打开工作台。以后可从桌面快捷方式启动。
4. 打开 **账号导入**，按页面指引连接自己的 Muse 账号。回到 **创作工作台**，点击「试试示例」，选 5 秒并生成。

也可以用 Git 安装。

~~~powershell
git clone https://github.com/yehaiya520/MuseVideo2API.git
cd MuseVideo2API
.\Start.cmd
~~~

首次安装需要访问 GitHub 和 PyPI。仅发布源码，仓库里不含 Windows 可执行程序、用户账号或预设密钥。遇到端口冲突、下载失败或登录问题，请查看[排查步骤](docs/GUIDE.md)。

## 选择你的创作方式

| 想完成的镜头 | 工作台操作 |
| --- | --- |
| 从文字构思开始 | 描述主体、动作和镜头运动，选择 4 至 30 秒的目标时长。画面比例默认交给 Muse 决定。 |
| 让一幅画动起来 | 添加图片并选择「首帧驱动」，描述希望发生的变化。 |
| 保留参考风格，重新构图 | 选择「自由参考」，点击素材编号，将引用插入提示词。 |
| 继续前一个镜头 | 从媒体库选取视频，在「视频编辑」和「视频续拍」中选择用途。 |
| 先做分镜再拍 | 切换到图片生成，预览结果后点击「用作参考」。 |

### 给镜头和风格留出独立的位置

在提示词框下方选择「镜头」和「风格」，正文和字数保持原样。每类可选一项，点击 × 即可清除。收藏提示词时会一起保存当前选项。

![镜头与风格胶囊，风格选择面板展示六种色样与说明](docs/directions.png)

**可以从这条提示词开始**

> 黄昏的山谷中，一艘小帆船缓慢穿过湖面。保持山脊和太阳的位置不变，让帆布轻轻鼓起，倒影随涟漪散开。镜头贴近水面向前推进，只保留风声和水声。

## 看清每次提交发生了什么

<table>
<tr>
<td width="46%"><img src="docs/progress.png" alt="工作台显示已收到 Muse 回复，等待视频结果"></td>
<td>

**准备 → 送达 → 生成 → 取回**

状态来自工作台观察到的页面反馈。界面显示经过的时间，避免用估计百分比代替真实进度。

同一浏览器资料内，相同请求可复用仍在运行的任务。送达异常持续存在时，服务会在条件允许时串行重试。收到回复或出现视频卡片后，会继续等待结果。

[了解重试条件和边界](docs/GUIDE.md#任务状态)

</td>
</tr>
</table>

截图使用演示数据和工作台内置插画。生成时长、分辨率、声音和画面内容由服务端决定。

## 接入已有工具

| HTTP 接口 | 用途 |
| --- | --- |
| POST /v1/videos | 创建视频任务，返回任务编号 |
| GET /v1/videos/{id} | 查询状态和成片地址 |
| POST /v1/images/tasks | 创建异步图片任务 |
| POST /v1/chat/completions | 多模态对话 |

在「系统设置」复制本机接口地址和密钥。「接入文档」会读取当前服务提供的接口清单。[查看可运行的 Python 示例](docs/API.md)。

## 本机数据与维护

- 工作台默认只监听本机回环地址。素材和提示词在提交时会发送给 Muse，请确认拥有使用权限。
- 请只使用本人拥有或获授权的账号。不要公开本机运行目录、登录会话、密钥、代理配置或原始日志。
- 本仓库维护工作台、启动程序和视频送达检测。生成服务与浏览器扩展在首次部署时单独获取，版本和校验值见 [setup_studio.py](setup_studio.py)。外部组件保留各自的许可证。
- [更新与备份](docs/GUIDE.md#更新与备份) · [安全说明](SECURITY.md) · [版本记录](CHANGELOG.md) · [MIT 许可证](LICENSE)
