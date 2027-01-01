# 安全说明

<sub>SECURITY</sub>

工作台面向单用户 Windows 本机部署。请保持服务只在本机可用，不要把端口映射到公网或共享网络。<br><sub>The studio is intended for one user on a Windows PC. Keep the server on the local machine. Do not expose its port to the internet or a shared network.</sub>

- 只安装检查并信任的扩展。像保护密码一样保管登录会话、Cookie 和本机密钥。<br><sub>Review extensions before installing them. Protect sessions, cookies and local keys like passwords.</sub>
- 提示词和素材会发送到 Muse。只上传有权处理的内容，账号池内的账号应允许互相共享这些素材。<br><sub>Prompts and files are sent to Muse. Use only material you have permission to share with Muse and with other accounts in the same pool.</sub>
- 不要分享 `.local`、`.venv`、浏览器资料或原始日志。更新前备份作品并结束任务，核对 GitHub 下载来源。<br><sub>Keep runtime folders, browser profiles and raw logs private. Back up your work, finish active jobs and verify the GitHub download source before updating.</sub>

## 报告问题

<sub>REPORTING A PROBLEM</sub>

一般故障请提供系统、Python 和工作台版本、复现步骤与脱敏报错。请勿在公开 Issue 中贴密钥、登录链接或私人截图。<br><sub>For ordinary bugs, include the OS, Python and studio versions, steps to reproduce and a redacted error. Leave credentials, sign-in links and private screenshots out of public issues.</sub>

安全缺陷请优先使用仓库的私密漏洞报告入口。若入口不可用，只提交不含敏感细节的联系请求。<br><sub>For security issues, use private vulnerability reporting if available. Otherwise, ask the maintainer for a private contact channel without posting sensitive details.</sub>
