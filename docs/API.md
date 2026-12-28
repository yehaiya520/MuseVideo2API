# 本机 API 快速入门

先在「账号池」确认至少一个账号可用。在「系统设置」复制密钥，将它放进本地进程的 MUSE_API_KEY 环境变量中。不要将密钥写入源码、截图或公开的 Issue。

## 提交一次，按编号查询

下面的例子只执行一次创建请求。它会消耗真实生成额度。如中断查询，请保留打印的任务编号，在「任务记录」查看结果，避免重新运行创建步骤。

~~~python
import os
import time
from urllib.parse import urlsplit

import requests

base = "http://127.0.0.1:18610"
auth = {"Authorization": "Bearer " + os.environ["MUSE_API_KEY"]}
payload = {
    "model": "muse-video-2.0",
    "duration": 5,
    "prompt": "一艘纸船漂过平静的湖面，低机位跟拍，自然水声。",
}
response = requests.post(base + "/v1/videos", json=payload, headers=auth, timeout=60)
response.raise_for_status()
task_id = response.json()["id"]
print("Task", task_id, flush=True)

for _ in range(240):
    time.sleep(3)
    response = requests.get(f"{base}/v1/videos/{task_id}", headers=auth, timeout=20)
    response.raise_for_status()
    job = response.json()
    if job["status"] in {"completed", "success", "succeeded", "done"}:
        url = job.get("url") or (job.get("result") or {}).get("url")
        if not url:
            continue
        path = urlsplit(url).path
        if not path.startswith("/v1/media/"):
            raise ValueError("Unexpected media path")
        print(base + path)
        break
    if job["status"] in {"failed", "error", "cancelled", "canceled"}:
        raise RuntimeError(job.get("error") or job["status"])
else:
    print("Polling stopped. Check the task in the studio before resubmitting.")
~~~

## 参数与行为

| 字段 | 说明 |
| --- | --- |
| prompt | 画面描述、主体动作、声音和镜头要求 |
| duration | 可选，4 到 30 秒的整数。省略时由 Muse 根据提示词决定，续拍时表示新增长度 |
| aspect_ratio | 例如 16:9 或 9:16。自动适配时省略该字段，也不要传 size |
| images | 按引用顺序提供素材的 data URL 数组，编码后的请求体会大于原始文件 |
| video_mode | 有参考视频时可选 edit 或 extend，extend 的 duration 指新增秒数，返回完整合片 |
| extra | 补充要求，可留空 |

工作台的状态来自页面观察。progress 字段不表示精确的渲染百分比。服务端接口及可选参数以本机 /openapi.json 为准。不要向浏览器页面、第三方域名或公开代码仓库发送本机密钥。


### 续拍结果

向 POST /v1/videos 提交 video_mode 为 extend 的请求时，第一段视频是原片。轮询返回 completed 后，result.url 和 /v1/videos/{id}/content 指向完整成片。extension 对象包含 source、added、total（均为秒）、anchors（附加参考帧数）和 method（muse 表示 Muse 合成，copy 表示本地拼接并复制视频流，normalize 表示本地统一规格后拼接）。客户端不应再次拼接。quota_wait 表示正处理额度不足，quota_switches 为本任务因额度换号的次数。继续查询原编号即可。

### 本机补拼

在已有原片和迟到的独立续段时，以本机密钥调用 `POST /studio-join`。请求体为 multipart/form-data，文件字段为 `original` 和 `segment`，可选查询参数 `seconds` 指定预期新增时长。原片不超过 120 秒，每个文件不超过 40 MiB。成功时返回 `result.url` 和 `extension`，只生成本机作品，不提交云端任务。并发补拼会返回 409，时长或内容不符会返回 422。调用前请确认两个文件属于同一项目。
