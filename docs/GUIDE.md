# 使用手册

<sub>USER GUIDE　 /　 MuseVideo2API</sub>

[安装](#安装与首次登录) · [对话](#主聊天) · [创作](#素材与提示词) · [任务](#任务状态) · [账号](#切换账号) · [维护](#更新与备份)<br><sub>[Install](#安装与首次登录) · [Chat](#主聊天) · [Studio](#素材与提示词) · [Tasks](#任务状态) · [Accounts](#切换账号) · [Updates](#更新与备份)</sub>

## 安装与首次登录

<sub>SETUP</sub>

在 Windows 10 或 11 上安装 Python 3.12 x64 和 Chrome 或 Edge。解压源码到自己的本地目录，双击 **Start.cmd**。不要直接在压缩包或共享同步文件夹中运行。<br><sub>Install Python 3.12 x64 and Chrome or Edge on Windows 10 or 11. Extract the source into a private local folder and run <code>Start.cmd</code>. Avoid shared folders and running directly from the archive.</sub>

首次启动会创建独立环境，下载并校验生成服务，然后打开浏览器。默认地址为 `http://127.0.0.1:18610/studio/`。以后可用桌面快捷方式启动同一套程序。<br><sub>The first launch creates an isolated environment, downloads and verifies the backend, then opens the studio at the address above. The desktop shortcut starts the same application.</sub>

1. 打开「账号导入」，复制扩展目录。检查源码和权限后，在浏览器扩展管理页加载已解压的扩展。<br><sub>In Account Import, copy the extension folder path. Review its code and permissions, then load the unpacked extension in your browser.</sub>
2. 将本机服务地址和密钥填入扩展。用根地址，省略 `/v1`。<br><sub>Enter the local server URL and key in the extension. Use the base URL without <code>/v1</code>.</sub>
3. 在同一浏览器资料中登录自己的 Muse 账号，确认导入，在「账号池」点「测试」。登录失效时重新导入。<br><sub>Sign in to Muse in the same browser profile, confirm the import and click Test in the account pool. Repeat the import if the session expires.</sub>

## 主聊天

<sub>CHAT</sub>

点击图片或视频可以预览，按住左键拖动可调整发送顺序。发送前对照缩略图检查“图一”“图二”指的是哪份素材。可以只发文件，也可以在生成中追加消息。<br><sub>Click an image or video to preview it. Drag to change the order and check which files your prompt calls image one and image two. Send files on their own or add a message while generation is in progress.</sub>

按 **Ctrl + K** 搜索消息。文字和上传附件保存在当前浏览器资料中，生成结果引用媒体库里的文件。删除作品后，历史消息里的引用可能失效。<br><sub>Press Ctrl + K to search. The browser profile stores messages and uploads. Generated media links point to the local library and may stop working if you delete the files.</sub>

「已连接」表示当前账号的消息接收已就绪。工作台检查主聊天、最新旁聊和已绑定的会话。打开最新旁聊可能让官页将其标为已读。其他历史旁聊不一定会自动同步。<br><sub>Connected means the receiver is ready for this account. It checks the main chat, the latest side conversation and linked threads. Opening the latest thread may mark it as read in Muse. Older unlinked threads may need to be opened separately.</sub>

### 连续语音输入

<sub>Dictation</sub>

点麦克风开始听写，暂停时可以改字。结束后检查标点和人名，点「还原原文」可撤回本次自动整理。语音识别取决于浏览器，可能需要联网。<br><sub>Start dictation with the microphone and pause to edit. Check names and punctuation before sending. Restore original undoes the latest automatic cleanup. Browser speech recognition may require a network connection.</sub>

在支持录音的浏览器里，原声可试听、下载或手动「加为附件」。发送文字不会自动发送原声。刷新或重新录制前先下载要保留的录音。<br><sub>Where recording is supported, you can play, download or explicitly attach the audio. Sending the text alone keeps the recording local. Download it before refreshing or recording again.</sub>

### 文档卡片

<sub>Markdown files</sub>

<table>
<tr>
<td width="58%" valign="top"><img src="task.png" alt="任务摘要中的文档 / Document in a task summary"></td>
<td width="42%" valign="top"><img src="menu.png" alt="编辑器与导出菜单 / Editor and export menu"></td>
</tr>
</table>

从任务摘要或对话点开 MD 文件。已有预览可以先读，取到原件后才能编辑。右上角「…」可查看源码、复制、下载、导出 PDF 或打印。保存前会检查原版本。<br><sub>Open an MD card from a task or a message. Read the preview while the original loads. Once it arrives you can edit, view the source, copy, download, export a PDF or print. The editor checks the original version before saving.</sub>

如果原件变了，先下载草稿再重开。标明「本机副本」的修改只保存在本地。删除前核对提示，删除 Muse 原件无法撤销。<br><sub>If the original changed, download your draft before reopening. Edits to a local copy stay on this device. Check the confirmation carefully because deleting the Muse original cannot be undone.</sub>

### 定时任务

<sub>Scheduled tasks</sub>

<table>
<tr>
<td width="42%"><img src="schedule.png" alt="定时任务的权限和运行记录 / Schedule permissions and run history"></td>
<td>

可以试着发一句“5 分钟后提醒我检查短片结尾，只提醒一次”。收到确认后，在「任务动态」顶部展开「预定任务」。<br><sub>Try asking Muse to remind you once in five minutes to review the ending. After confirmation, expand Scheduled tasks in Task activity.</sub>

点击任务查看时间、权限和运行记录。「在聊天中编辑」会填入任务名称，补充要求后由你发送。可用操作以当前 Muse 账号为准。<br><sub>Select the task to see its time, permissions and run history. Edit in chat fills in the task name. Add your changes and press Send. Available actions depend on the account.</sub>

</td>
</tr>
</table>

## 素材与提示词

<sub>STUDIO</sub>

创作工作台最多添加 10 个素材，单个不超过 40 MiB，合计不超过 100 MiB。参考视频每段最长 120 秒。实际支持的类型、数量和规格还受 Muse 限制。<br><sub>The studio accepts up to 10 references, 40 MiB per file and 100 MiB in total. Each reference video can be up to 120 seconds. Muse may impose additional limits.</sub>

<table>
<tr>
<td width="45%"><img src="directions.png" alt="镜头与风格选择 / Camera and style controls"></td>
<td>

视频可选「首帧驱动」或「自由参考」。用素材编号指定引用，按 **Ctrl + Enter** 提交。横竖比例和时长可以交给 Muse 决定，也可以指定 4 至 30 秒。<br><sub>Use a starting frame or free references. Insert references by number and press Ctrl + Enter to submit. Leave the aspect ratio and duration to Muse or request 4–30 seconds.</sub>

镜头和风格各选一项，点 × 清除。收藏提示词会保留选择。图片模式只用风格，切回视频时恢复镜头。<br><sub>Pick one camera move and one style. Clear either with ×. Favorites retain both settings. Image mode uses only style and restores the camera move when you return to video.</sub>

</td>
</tr>
</table>

### 续拍与换号

<sub>Extending a clip</sub>

只保留一段视频原片，在该版本下点「续拍」。时长填写要增加的秒数。取得独立续段后工作台会尝试自动拼接，用「回看接点」检查衔接。<br><sub>Keep one source clip, choose Extend under it and enter the number of seconds to add. The studio tries to join a separate extension automatically. Replay the cut to check continuity.</sub>

如果续段稍后单独到达，下载后在原消息下选「本机补拼」。原片和续段各不超过 40 MiB，处理时保持页面打开。已收到完整成片时无需再拼接。<br><sub>If the segment arrives later, download it and use Join locally under the original message. Keep the page open and each file within 40 MiB. A finished video needs no further joining.</sub>

## 切换预览作品

<sub>LIBRARY</sub>

<table>
<tr>
<td width="47%"><img src="preview.png" alt="作品选择与下载 / Browse and download artwork"></td>
<td>

用左右箭头浏览图片和视频。「最新」会刷新列表并跳到刚入库的作品。点「用作参考」开始下一版，或暂停视频后「取当前帧」。<br><sub>Browse images and videos with the arrows. Latest refreshes the library and shows the newest item. Use a work as a reference or pause a clip to capture the current frame.</sub>

聊天中收到的原图取回后才入库。缩略图、视频封面和上传参考不会当作最终作品。<br><sub>Chat images enter the library once the originals are retrieved. Thumbnails, video covers and uploaded references do not count as finished work.</sub>

</td>
</tr>
</table>

## 任务状态

<sub>TASK ACTIVITY</sub>

「任务动态」可以展开每一步，查看说明、子任务和附件。「任务记录」里可以复制完整提示词。刷新页面后优先用原任务编号继续查询。<br><sub>Open Task activity to inspect each step, subtask and attachment. Copy the full prompt in Task history. After a refresh, check the existing task ID first.</sub>

| 当前提示<br><sub>Status</sub> | 怎么处理<br><sub>What to do</sub> |
| --- | --- |
| 等待空闲账号<br><sub>Queued</sub> | 在设置里检查排队时限。<br><sub>Check the queue timeout in Settings.</sub> |
| 未确认送达<br><sub>Delivery unconfirmed</sub> | 先核对 Muse 原会话。重发可能重复计费。<br><sub>Check the original thread before resending to avoid a second charge.</sub> |
| 已收到 Muse 回复<br><sub>Reply received</sub> | 文字可能先到。检查媒体卡片和任务步骤。<br><sub>Text may arrive first. Check the media card and task steps.</sub> |
| 正在取回作品<br><sub>Retrieving media</sub> | 等文件保存完再下载。<br><sub>Wait for the local copy before downloading.</sub> |

<p align="center"><img src="progress.png" width="390" alt="等待视频结果 / Waiting for a video"></p>

主聊天的等待提示不会结束接收。API 调用有独立时限。关闭标签页后本机服务仍可能运行，重启服务或关机会中断运行中的任务。<br><sub>A chat wait notice leaves the receiver active. API calls have separate timeouts. The service may keep running after a tab closes. Restarting it or shutting down interrupts active jobs.</sub>

## 切换账号

<sub>ACCOUNTS</sub>

![账号池与当前连接 / Account pool and active connection](accounts.png)

点目标行的「切换账号」。连接成功后，新任务会优先使用这个账号，原来的额度冷却和自动换号规则继续生效。已绑定的会话与文件保留原账号归属。<br><sub>Select Switch account on the desired row. Once connected, new jobs prefer that account. Cooldowns and automatic switching still apply. Existing threads and files stay linked to their owners.</sub>

**只把可以共享素材的账号放在同一池里。** 额度耗尽后，接续任务可能向另一个账号重新提交请求、上下文、原件和已确认的补充内容。私人记忆、远端工作区与渲染进度不会迁移。<br><sub>Only pool accounts that may share files. After a quota limit, a handoff may submit the request, context, source files and confirmed follow-ups to another account. Private memories, remote workspaces and rendering progress do not transfer.</sub>

## 更新与备份

<sub>UPDATES & BACKUPS</sub>

「一键更新」检查 GitHub 正式版。想用主分支的新功能，请在任务结束后备份并退出后台，再用新版源码覆盖程序文件，保留 `.local`，重新运行 **Start.cmd**。<br><sub>One-click updates check GitHub Releases. To use the latest main branch, finish active tasks, back up your data and stop the service. Replace the application files, keep <code>.local</code> and run <code>Start.cmd</code> again.</sub>

源码版作品默认放在 `.local/muse2api-main/data/media`。换电脑前另存作品。不要分享整个运行目录，其中含登录会话和密钥。<br><sub>Source installs store media in the folder above. Back up your work separately before moving computers. The runtime directory contains credentials and should stay private.</sub>

## 旧桌面版迁移

<sub>OLDER DESKTOP INSTALLATIONS</sub>

只适用于早期独立安装在 `%LOCALAPPDATA%` 的桌面版。新安装和它生成的快捷方式共用同一套文件，无需迁移。<br><sub>Only older standalone desktop installations under <code>%LOCALAPPDATA%</code> need migration. A new installation and its shortcut already share the same files.</sub>

先在源码目录运行第一条命令检查差异。确认备份并停止旧后台后，才运行第二条。<br><sub>Run the first command in the source folder to inspect differences. Back up the old installation and stop its service before running the second.</sub>

~~~powershell
.\.venv\Scripts\python.exe sync_runtime.py
.\.venv\Scripts\python.exe sync_runtime.py --apply
~~~

迁移只更新工作台文件，备份位置会打印到终端。原账号、依赖和生成服务不会迁移。回退时先停后台，再按原目录结构复制备份。<br><sub>Migration replaces only studio files and prints the backup location. It does not move accounts, dependencies or the backend. To roll back, stop the service and restore the backup with its folder structure intact.</sub>

## 常见问题

<sub>TROUBLESHOOTING</sub>

**启动失败**　用 `py -3.12 --version` 检查 Python。确认能访问 GitHub 与 PyPI，然后重试。不要跳过安装校验。<br><sub>If startup fails, check Python with the command above and verify GitHub and PyPI connectivity. Retry without skipping integrity checks.</sub>

**端口占用**　先确认工作台是否已经运行。需要换端口时，在 PowerShell 中运行下面两行，并更新扩展地址。<br><sub>If the port is busy, check for an existing instance. To change ports, run these lines in PowerShell and update the extension URL.</sub>

~~~powershell
$env:MV_LOCAL_PORT = '18675'
.\Start.cmd
~~~

**未授权或生成失败**　从启动器重新打开，检查账号、额度与网络。如已重置密钥，请同步更新扩展和调用脚本。<br><sub>For authorization or generation errors, reopen through the launcher and check the account, quota and network. Update the extension and scripts after rotating a key.</sub>

[返回首页](../README.md) · [本机 API](API.md)<br><sub>[Home](../README.md) · [Local API](API.md)</sub>
