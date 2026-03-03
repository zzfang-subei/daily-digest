# Daily Digest - 每日智能简报

自动从 Get笔记 + Flomo 拉取当日内容，使用 Claude AI 生成精简的每日智能简报，写入 Obsidian 并推送到飞书群。

## 功能

- **数据源**：Get笔记（语音/文字笔记）+ Flomo（碎片笔记）
- **AI 整理**：Claude 生成 3 板块简报（选题 & 素材 → 今日行动 → 军师观察）
- **输出**：
  - Obsidian 每日笔记（日报 + 任务，兼容 Tasks 插件）
  - Obsidian 选题池（长期选题自动沉淀）
  - 飞书群卡片推送
- **自动化**：macOS launchd 每天定时执行（休眠唤醒后自动补执行）
- **跨日关联**：读取近 3 天历史，AI 自动去重、延续、追踪搁置任务
- **Token 自动刷新**：Get笔记 JWT 通过 Playwright 自动刷新
- **错误通知**：任何步骤异常自动推送飞书提醒

## 快速开始

### 1. 安装依赖

```bash
pip3 install -r requirements.txt
playwright install chromium
```

### 2. 配置

```bash
cp .env.example .env
# 编辑 .env，填入你的各项配置
```

**需要配置的项：**

| 配置项 | 获取方式 |
|---|---|
| Flomo Token | 登录 flomoapp.com → F12 → Network → Authorization 头 |
| AI API Key | 云雾 (yunwu.ai) 或其他 OpenAI 兼容 API |
| Obsidian 路径 | 你的 Obsidian vault 绝对路径 |
| 飞书 Webhook | 飞书群 → 设置 → 群机器人 → 自定义机器人 |

### 3. 首次登录 Get笔记

```bash
python3 token_manager.py --login
```

会打开浏览器窗口，登录 biji.com 后自动保存登录状态，之后每次运行会自动刷新 token。

### 4. 手动运行测试

```bash
python3 main.py
```

### 5. 设置定时执行

```bash
# 推荐：launchd（休眠唤醒后会补执行）
bash setup_launchd.sh

# 或者：cron（需要电脑开机才执行）
bash setup_cron.sh
```

## 文件说明

```
daily-digest/
├── main.py              # 主流程编排
├── get_biji.py          # Get笔记数据拉取
├── flomo_reader.py      # Flomo 数据拉取
├── token_manager.py     # Get笔记 token 自动刷新（Playwright）
├── ai_processor.py      # AI 整理（含 system prompt）
├── obsidian_writer.py   # Obsidian 写入（日报 + 任务 + 选题池）
├── feishu_sender.py     # 飞书卡片推送
├── setup_launchd.sh     # macOS launchd 定时设置
├── setup_cron.sh        # cron 定时设置（备选）
├── .env.example         # 配置模板
└── requirements.txt     # Python 依赖
```

## 自定义 AI Prompt

AI 的整理风格在 `ai_processor.py` 的 `SYSTEM_PROMPT` 中定义。你可以根据自己的需求修改：
- 输出板块和格式
- 语言风格（当前为「军师」风格）
- 分类规则和优先级标准
- 来源标识图标

## 注意事项

- Get笔记的 token 每 30 分钟过期，首次需手动登录，之后通过 Playwright 自动刷新
- Flomo 的 Bearer token 长期有效，一般无需更新
- launchd 定时任务在电脑休眠唤醒后会自动补执行错过的任务
- 同日重复运行会覆盖当天内容（不会重复累加）
