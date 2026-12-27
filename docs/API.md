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
    if job["status"] == "completed":
        path = urlsplit(job["url"]).path
        if not path.startswith("/v1/media/"):
            raise ValueError("Unexpected media path")
        print(base + path)
        break
    if job["status"] in {"failed", "error", "cancelled"}:
        raise RuntimeError(job.get("error") or job["status"])
else:
    print("Polling stopped. Check the task in the studio before resubmitting.")
~~~

## 参数与行为

| 字段 | 说明 |
| --- | --- |
| prompt | 画面描述、主体动作、声音和镜头要求 |
| duration | 工作台支持 4 到 30 秒的整数目标值 |
| aspect_ratio | 例如 16:9 或 9:16。自动适配时省略该字段，也不要传 size |
| images | 按引用顺序提供素材的 data URL 数组，编码后的请求体会大于原始文件 |
| video_mode | 有参考视频时可选 edit 或 extend |
| extra | 补充要求，可留空 |

工作台的状态来自页面观察。progress 字段不表示精确的渲染百分比。服务端接口及可选参数以本机 /openapi.json 为准。不要向浏览器页面、第三方域名或公开代码仓库发送本机密钥。
