# ima 知识库导出助手

在支持本机运行 Skill 的 AI 助手里，用对话选择腾讯 ima 知识库，把可下载的原文件保存到电脑。支持多库、子文件夹、重复运行和逐库下载记录。

[下载分享包](downloads/ima-export-bundle.zip) · [只下载 Skill](downloads/ima-export.zip) · [查看图文指南](docs/guide.pdf)

## 第一次使用

1. 打开上方分享包链接，点击下载按钮。解压外层压缩包，将里面的 `ima-export.zip` 拖进 Codex 桌面端。
2. 发送「请把附件中的 ima-export 安装为本机个人 Skill，检查运行环境，先不要下载文件。」
3. 安装完成后发送「请用 $ima-export 列出我的知识库。」已有本机授权时，直接核对账号和库名。
4. 如果需要授权，点弹窗左下角的「打开授权页」，到[腾讯 ima 授权页](https://ima.qq.com/agent-interface)第 2 步获取 API Key。在密钥弹窗底部点「一键复制」，回到本机弹窗粘贴，看到「已识别两项信息」后点击「连接」。
5. 根据本次列表回复「导出第 2 个知识库」或「把第 1、3 个库下载到桌面」。建议先试一个小库。

![Mac 单弹窗授权界面](docs/connect-mac.png)

请使用自己的账号，仅下载有权保存的内容。不要把密钥粘贴到聊天、工单或仓库中。已有密钥时请使用保存的两行配置，重新获取会使旧密钥失效。成功后凭证会以明文保存到本机 `~/.config/ima-export/account.json`，请使用个人电脑和独立系统账号。

## 下载结果

默认位置为用户目录下的 `Downloads/ima知识库`。每个知识库对应一个文件夹和下载记录，文件名末尾的短码用来区分同名文件。

- 支持有权限的 PDF、办公文档、图片、录音、Markdown 等原件。网页链接、公众号文章、笔记、会话和视频解析不导出。
- 下载中断后可重复同一指令。已存在的同路径、同名、同 ID 非空文件会跳过，工具不比较内容版本。需要最新原件时请指定新的空目录。
- 按整个知识库导出。请检查下载记录中的跳过和失败项目。

## 系统要求

需要 Python 3.9 或更高版本、桌面环境和网络连接。Mac 使用 Swift 命令行工具与 Command + V，Windows 使用 Python Tk 与 Ctrl + V。Windows 分支尚未在 Windows 实机验证。

## 开发与验证

源代码位于 [ima-export](ima-export/)，对话调用规则和命令行用法见 [SKILL.md](ima-export/SKILL.md)。在仓库根目录运行以下离线测试，无需真实凭证。

```sh
python3 -B -m unittest discover -s tests -v
```

本项目为独立工具，与腾讯官方无隶属关系。
