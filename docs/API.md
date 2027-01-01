# 本机 API

<sub>LOCAL HTTP API</sub>

在「账号池」确认至少一个账号可用。从「系统设置」复制密钥，放入本地进程的 `MUSE_API_KEY` 环境变量。服务地址和参数以当前安装的「接入文档」和 `/openapi.json` 为准。<br><sub>Check that at least one account is available. Copy the key from Settings into the local process environment as <code>MUSE_API_KEY</code>. See the API page and <code>/openapi.json</code> on your installation for the active address and schema.</sub>

| 方法与路径<br><sub>Endpoint</sub> | 用途<br><sub>Purpose</sub> |
| --- | --- |
| `POST /v1/videos` | 创建视频任务<br><sub>Create a video job</sub> |
| `GET /v1/videos/{id}` | 查询状态与成片地址<br><sub>Check status and get the output URL</sub> |
| `POST /v1/images/tasks` | 异步生成图片<br><sub>Queue an image job</sub> |
| `POST /v1/chat/completions` | 多模态对话<br><sub>Chat with text and media</sub> |

## 提交一次，按编号查询

<sub>SUBMIT ONCE AND POLL BY ID</sub>

以下 Python 示例需要 `requests`，会实际消耗生成额度。若查询中断，保留打印的编号，先在「任务记录」核对。重复运行会创建新任务。<br><sub>This example requires the Python <code>requests</code> package and uses real generation quota. If polling stops, look up the printed ID in Task history before running the script again. Each run creates a new job.</sub>

示例提示词是“一艘纸船漂过平静的湖面，低机位跟拍，自然水声。”<br><sub>The prompt asks for a low tracking shot of a paper boat drifting across a calm lake, with natural water sounds.</sub>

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

<sub>REQUEST FIELDS</sub>

| 字段<br><sub>Field</sub> | 说明<br><sub>Usage</sub> |
| --- | --- |
| `prompt` | 描述主体、动作、声音和镜头。<br><sub>Describe the subject, motion, sound and camera.</sub> |
| `duration` | 可选整数，4 至 30 秒。省略时交给 Muse 决定。<br><sub>Optional integer from 4 to 30 seconds. Omit to let Muse decide.</sub> |
| `aspect_ratio` | 如 `16:9` 或 `9:16`。自动适配时同时省略此项和 `size`。<br><sub>Use a ratio such as 16:9 or 9:16. For automatic sizing, omit both this field and <code>size</code>.</sub> |
| `images` | 按顺序提供素材的 data URL 数组。编码会增加请求体积。<br><sub>Supply an ordered array of data URLs. Encoding increases the request size.</sub> |
| `video_mode` | 使用参考视频时可选 `edit` 或 `extend`。<br><sub>Choose edit or extend when providing a video reference.</sub> |
| `extra` | 补充要求，可留空。<br><sub>Optional additional instructions.</sub> |

`progress` 根据页面反馈更新，无法精确表示渲染百分比。`quota_wait` 表示正在处理额度限制，`quota_switches` 记录本任务因此换号的次数。继续查询原编号即可。<br><sub>Progress reflects observed page activity. During a quota wait, keep polling the same ID. The switch count reports how many account handoffs the quota limit caused.</sub>

### 续拍结果

<sub>Extended clips</sub>

选 `extend` 时，第一段视频是原片，`duration` 为新增秒数。完成后 `result.url` 和 `/v1/videos/{id}/content` 指向完整成片，无需再次拼接。<br><sub>In extend mode, the first video is the source and duration specifies the seconds to add. Both output locations return the joined video. Use it directly.</sub>

`extension` 中的 `source`、`added`、`total` 分别表示原片、新增段和总时长，单位为秒。`anchors` 是附加参考帧数。`method` 为 `muse`、`copy` 或 `normalize`。<br><sub>The extension object reports source, added and total seconds, plus the number of anchor frames. The method identifies a Muse join, a local stream copy or a local join after format conversion, respectively.</sub>

### 本机补拼

<sub>Joining a late segment</sub>

用本机密钥向 `POST /studio-join` 提交 `multipart/form-data` 文件字段 `original` 和 `segment`。可用查询参数 `seconds` 指定预期新增时长。原片最长 120 秒，单个文件不超过 40 MiB。<br><sub>Authenticate locally and submit both files as multipart form data. The optional seconds query parameter sets the expected extension length. The source may be up to 120 seconds and each file up to 40 MiB.</sub>

成功返回 `result.url` 和 `extension`，不创建云端任务。并发补拼返回 `409`，时长或内容不符返回 `422`。请先确认两段属于同一项目。<br><sub>A successful local join returns the result URL and extension metadata without starting a cloud job. A concurrent join returns 409. A duration or content mismatch returns 422. Check that the clips belong together.</sub>

[返回首页](../README.md) · [使用手册](GUIDE.md)<br><sub>[Home](../README.md) · [User guide](GUIDE.md)</sub>
