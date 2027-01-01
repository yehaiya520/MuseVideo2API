<p align="center">
  <img src="docs/cover.png" width="100%" alt="MuseVideo2API · 从分镜到成片 / From storyboard to final cut">
</p>

<p align="center">
  <strong>在 Windows 上用 Muse 改图、拍片、续拍。</strong><br><sub>Edit images and extend video clips with Muse on Windows.</sub>
</p>

<p align="center">
  <a href="https://github.com/yehaiya520/MuseVideo2API/archive/refs/heads/main.zip"><strong>源码</strong></a> · <a href="#快速开始">安装</a> · <a href="docs/GUIDE.md">手册</a> · <a href="docs/API.md">API</a> · <a href="CHANGELOG.md">更新</a><br><sub><a href="https://github.com/yehaiya520/MuseVideo2API/archive/refs/heads/main.zip">ZIP</a> · <a href="#快速开始">Setup</a> · <a href="docs/GUIDE.md">Guide</a> · <a href="docs/API.md">API</a> · <a href="CHANGELOG.md">Changelog</a></sub>
</p>

![创作工作台，左侧调镜头，右侧看成片 / Studio controls and video preview](docs/studio.png)

**MuseVideo2API** 是一款非官方的 Windows 本地工作台。用浏览器操作，或者从脚本调用本机 HTTP API。工作台免费，图片和视频由 Muse 云端生成，使用你自己账号的额度。<br><sub>MuseVideo2API is an unofficial Windows client with a browser interface and a local HTTP API. The app is free. Muse generates images and videos in the cloud using your account’s allowance.</sub>

## 快速开始

<sub>QUICK START</sub>

1. 安装 [Python 3.12 x64](https://www.python.org/downloads/windows/)，保留 Python Launcher。准备好 Chrome 或 Edge。<br><sub>Install Python 3.12 x64 with the Python Launcher on Windows 10 or 11. Have Chrome or Edge installed.</sub>
2. [下载源码](https://github.com/yehaiya520/MuseVideo2API/archive/refs/heads/main.zip)，解压到可写目录，双击 **Start.cmd**。首次启动需要访问 GitHub 和 PyPI。<br><sub>Extract the ZIP to a writable folder and double-click <code>Start.cmd</code>. The first launch needs access to GitHub and PyPI.</sub>
3. 打开「账号导入」，按提示连接 Muse，在「账号池」点「测试」。回到工作台，点「试试示例」就能开始。<br><sub>Open Account Import, connect Muse, then select Test in the account pool. Back in the studio, choose Try an example.</sub>

<details>
<summary>用 Git 安装<br><sub>Install with Git</sub></summary>

~~~powershell
git clone https://github.com/yehaiya520/MuseVideo2API.git
cd MuseVideo2API
.\Start.cmd
~~~

</details>

## 从一张图开始

<sub>FROM STILL TO VIDEO</sub>

在对话里点图片下的「修改」，说一句“把热气球改成深蓝色”。选好版本，点「生成视频」，再描述它怎么动。<br><sub>Choose Edit under an image and ask Muse to turn the balloon indigo. Pick the version you like, select Generate video and describe the motion.</sub>

![热气球改色前后 / The same balloon in orange and indigo](docs/editing.png)

**多份参考素材可以一起发。** 单击缩略图预览，按住左键拖动排序。比如前两张图定画风，第三段视频定运镜。<br><sub>Send several references together. Click a thumbnail to preview it or drag to reorder. Here the first two images set the style and the video shows the camera movement.</sub>

![两张参考图与一段视频 / Two image references and a video](docs/tray.png)

## 在对话里跟进

<sub>CHAT & TASKS</sub>

生成过程中可以继续补充要求。连接当前账号后，工作台也会接收 Muse 主动发来的消息。回复里的选项可以直接点，选中的内容会发给 Muse。<br><sub>Add details while a task runs. The connected account can receive messages initiated by Muse. Clicking a reply option sends that choice to Muse.</sub>

![聊天、文档卡片和任务动态 / Chat, document cards and task activity](docs/chat.png)

**续拍一段，回看接点。** 在原片下点「续拍」，说清下一镜要发生什么。收到独立续段后，工作台会尝试在本机拼接。打开右侧「任务动态」，可以查看步骤、播放随步骤返回的视频，或跳回原消息。<br><sub>Choose Extend under the clip and describe the next shot. When Muse returns a separate segment, the studio tries to join it locally. Open Task activity to inspect a step, play its video or jump back to the conversation.</sub>

![五秒原片加五秒续拍，任务详情中预览成片 / A five-second clip and a five-second extension in Task activity](docs/continuation.png)

**镜头表也能直接改。** 点击对话或任务里的 Markdown 卡片，在右侧读原文、改标题和列表，或者导出 PDF。<br><sub>Open a Markdown card in chat or task details to read the original, edit headings and lists, or export a PDF alongside the conversation.</sub>

![聊天旁的 Markdown 编辑器 / Editing a shot list alongside chat](docs/editor.png)

[查看定时任务、账号切换与原图下载](docs/GUIDE.md) · [用 Python 提交视频任务](docs/API.md)<br><sub>[Schedules, account switching and original files](docs/GUIDE.md) · [Submit a video job with Python](docs/API.md)</sub>

---

截图中的账号和对话为演示数据。帆船短片与热气球来自实际生成测试。请勿在 [Issues](https://github.com/yehaiya520/MuseVideo2API/issues) 中公开账号凭据或私人素材。<br><sub>Accounts and conversations shown here are examples. The sailboat clip and balloon images came from generation tests. Keep credentials and private media out of public issues.</sub>

[安全说明](SECURITY.md) · [MIT 许可证](LICENSE)<br><sub>[Security](SECURITY.md) · [MIT License](LICENSE)</sub>
