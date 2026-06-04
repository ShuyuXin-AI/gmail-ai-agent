# Gmail AI Agent

基于 Hermes Agent、Gmail API 与 LLM，搭建个人邮件自动化处理 Agent，完成 7000+ 封历史积压邮件的批量整理与分类；设计"规则层（Gmail Filter）+ AI 层（LLM）"双层处理架构，实现新邮件自动筛选、真人邮件识别、个性化回复草稿生成，并通过 Hermes Cron 定时调度、Telegram Bot 实时推送结果，形成"自动处理 → 即时提醒 → 人工审核"闭环。

## 功能

- 规则层：Gmail Filter 自动分类新邮件（领英/在线课程/韩语学习/宗教内容/营销推送），营销类直接归档跳过收件箱
- AI 层：LLM 分析邮件语义，识别真人来信、判断优先级、生成个性化中文回复草稿
- 人机协同：草稿存入 Gmail 草稿箱，用户确认后发送，规避误发风险
- 自动调度：Hermes Cron 每2小时执行，Telegram Bot 推送处理结果

## 技术栈

- Gmail API（OAuth 2.0）— 邮件读取、标签管理、草稿创建
- IMAP / himalaya CLI — 历史邮件批量处理
- LLM（via Hermes Agent）— 邮件语义分析与草稿生成
- Hermes Cron — 定时任务调度
- Telegram Bot Gateway — 结果推送通知

## 快速开始

### 1. 安装依赖

```bash
pip install google-api-python-client google-auth-httplib2 google-auth-oauthlib
```

### 2. 配置 Gmail API 凭据

参考 [Google Cloud Console](https://console.cloud.google.com/) 创建 OAuth 2.0 Desktop App 凭据，完成授权后生成 `google_token.json`。

### 3. 运行

```bash
python email_agent.py
```

### 4. 配置定时任务（可选）

在 Hermes Agent 中配置 Cron：

```
每2小时执行: python /path/to/email_agent.py
```

## 项目结构

```
gmail-ai-agent/
├── email_agent.py     # 核心脚本
└── README.md
```

## 注意事项

- 需要 Hermes Agent 运行环境
- Gmail API Token 存储于 `~/.hermes/google_token.json`，不要提交到 Git
- AI 不会直接发送邮件，所有草稿需人工确认
