# 更新记录

<sub>CHANGELOG</sub>

## main

- 聊天支持拖动附件排序。单击照常预览。修正中文听写空格、长回复截断和追问顺序。<br><sub>Drag attachments to reorder them and click to preview. Fixed excess spaces in Chinese dictation, truncated replies and misplaced follow-ups.</sub>
- 账号池可临时切换账号，原有的额度切换规则继续生效。当前连接可接收主动消息，任务动态增加预定任务。<br><sub>Choose a temporary account without changing quota handoffs. The active connection receives incoming messages. Task activity now includes schedules.</sub>
- 任务步骤支持视频和 Markdown 文件。修复详情重载后找不到文档的问题，打开时先显示已有预览。<br><sub>Task steps now show videos and Markdown files. Fixed document lookup after the details panel reloads. Available previews appear while the original loads.</sub>
- 聊天原图可以进入作品库。预览区新增上一条、下一条和最新作品，任务记录可复制提示词。<br><sub>Original chat images now appear in the library. Browse previous, next and latest works in the preview, and copy prompts from Task history.</sub>

## 2.6.0

源码启动和桌面快捷方式共用页面、服务入口和更新清单。更新会校验文件，安装失败时尝试回滚。旧安装可按[迁移说明](docs/GUIDE.md#旧桌面版迁移)同步。<br><sub>The source launcher and desktop shortcut share the same UI, service entry point and update manifest. Updates verify files and attempt rollback on failure. See the [migration guide](docs/GUIDE.md#旧桌面版迁移) for older installs.</sub>

## 2.5.0

按 Muse 的消息顺序显示段落、列表、链接、表情与媒体。保留不同消息中的重复文字，接收后续修订。旧记录无法还原从未保存的内容。<br><sub>Preserve Muse message order, formatting, links, emoji and media. Identical messages stay separate, and later revisions can arrive. Older records cannot restore data that was never stored.</sub>

## 2.4.1

改善附件预览、取帧与任务定位。刷新后恢复同一标签页的创作草稿，素材缺失时先提示。续拍前检查原片和参考帧。<br><sub>Improved attachment previews, frame capture and navigation from tasks. Refreshing restores the current tab’s draft and flags missing files. Extensions check the source and reference frames first.</sub>

## 2.4.0

在对话里改图和续拍。支持补充要求、按原编号恢复查询和本机补拼，修复流式回复重复及切换账号时的消息归属问题。<br><sub>Edit images and extend clips in chat. Add follow-ups, resume polling by task ID and join late segments locally. Fixed repeated streaming replies and message attribution across accounts.</sub>

## 2.1.1

新增六种运镜和六种风格，支持单独清除、键盘选择和收藏。<br><sub>Added six camera moves and six visual styles with independent controls, keyboard navigation and saved favorites.</sub>

## 2.1.0

首个公开源码版。支持文字、图片和视频参考，提供创作工作台、任务跟踪、账号管理与本机 API。<br><sub>First public source release with text, image and video references, a creative studio, task tracking, account management and a local API.</sub>
