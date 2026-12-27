# MuseVideo2API 2.1.1

## 镜头与风格胶囊

- 提示词下方新增两个独立胶囊，提供六种运镜和六种风格。点击胶囊可更换，点击 × 或再次选择可清除。
- 选项随生成请求提交，保留原始提示词、字数与补充要求。图片模式只应用风格，切回视频时恢复镜头。
- 刷新和收藏可保留选择，支持键盘操作和窄屏布局。

首次安装请下载 **Source code (zip)**，解压后运行 **Start.cmd**。已有源码版用户请先备份本机数据，停止后台后更新源码并保留 .local 目录。

[使用手册](https://github.com/yehaiya520/MuseVideo2API/blob/v2.1.1/docs/GUIDE.md)

# MuseVideo2API 2.1.0

首个公开源码版本，面向 Windows 10 / 11 x64。安装 Python 3.12 和 Chrome 或 Edge 后，下载下方 **Source code (zip)**，解压并运行 **Start.cmd**。

- 通过文字、图片和视频组织镜头，支持自由参考、首帧驱动、视频编辑和续拍。
- 工作台支持提示词收藏、自动比例、快捷时长、作品预览和素材复用。
- 任务面板区分准备、送达、生成和取回。支持刷新恢复、相同任务去重和有限的送达重试。
- 可在一个界面管理账号、任务、媒体、队列设置和本地 API。
- 源码与运行数据分开保存。首次安装从固定提交获取生成服务并校验，后续可在界面检查服务更新。

工作台可免费部署。生成需要自己的 Muse 账号和可用额度。外部服务变化可能影响可用性，实际结果以服务返回为准。

[快速开始](https://github.com/yehaiya520/MuseVideo2API#快速开始) · [使用手册](https://github.com/yehaiya520/MuseVideo2API/blob/main/docs/GUIDE.md) · [API 示例](https://github.com/yehaiya520/MuseVideo2API/blob/main/docs/API.md)
