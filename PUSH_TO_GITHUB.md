# Daily Briefing Skill - 推送到GitHub指南

## 方法1: 使用GitHub网页创建（推荐）

### 1. 在GitHub上创建新仓库

访问：https://github.com/new

**仓库设置：**
- Repository name: `daily-briefing-skill`
- Description: `Automated daily briefing system for low-altitude economy and urban renewal topics`
- Visibility: Public（或Private）
- **不要勾选**：
  - [ ] Add a README file（已经有README.md了）
  - [ ] Add .gitignore（已经有.gitignore了）

点击 **Create repository**

### 2. 添加远程仓库并推送

执行以下命令：

```bash
cd skills/daily-briefing
git remote add origin https://github.com/YOUR_USERNAME/daily-briefing-skill.git
git branch -M main
git push -u origin main
```

**注意：** 将 `YOUR_USERNAME` 替换为你的GitHub用户名

---

## 方法2: 使用GitHub CLI（如果已安装）

如果安装了 `gh` 命令行工具：

```bash
cd skills/daily-briefing
gh repo create daily-briefing-skill --public --description "Automated daily briefing system for low-altitude economy and urban renewal topics"
git push -u origin main
```

---

## 验证推送成功

推送完成后，访问：
```
https://github.com/YOUR_USERNAME/daily-briefing-skill
```

应该能看到：
- 📁 完整的文件结构
- 📄 SKILL.md（技能文档）
- 📁 scripts/（Python脚本）
- 📁 references/（配置和故障排查）
- 📁 assets/（部署指南）

---

## Skill内容概览

### 核心功能
- ✅ NewsData.io数据收集（带自检重试）
- ✅ 政府网站爬虫（8个部门）
- ✅ 智能分类和评分
- ✅ 飞书卡片推送（修复版）
- ✅ 推送历史管理

### 文件结构
```
daily-briefing-skill/
├── SKILL.md                          # 技能文档
├── README.md                          # 项目说明
├── requirements.txt                   # Python依赖
├── .gitignore                        # Git忽略文件
├── scripts/
│   ├── daily_report_runner_v8.py        # 主运行器
│   ├── collect_integrated_sources_v8.py  # 数据收集
│   ├── gov_crawler_v2.py              # 政府爬虫
│   ├── push_history_manager.py         # 历史管理
│   └── test_feishu_push.py           # 飞书测试
├── references/
│   ├── configuration.md                # 配置参考
│   └── troubleshooting.md             # 故障排查
└── assets/
    └── README.md                       # 部署指南
```

### 技术栈
- **Python**: 3.8+
- **依赖**: requests, beautifulsoup4, lxml
- **API**: NewsData.io, 飞书开放平台
- **数据源**: 8个政府网站 + NewsData.io

---

## 使用方式

推送成功后，其他人可以通过以下方式使用：

### 在OpenClaw中使用

1. 下载或clone仓库
2. 复制到 `~/.openclaw/skills/`
3. 配置Feishu凭证
4. 运行 `python scripts/daily_report_runner_v8.py`

### 独立使用

```bash
# 克隆仓库
git clone https://github.com/YOUR_USERNAME/daily-briefing-skill.git
cd daily-briefing-skill

# 安装依赖
pip install -r requirements.txt

# 运行
python scripts/daily_report_runner_v8.py
```

---

## 后续维护

### 更新Skill

当需要更新时：

```bash
cd skills/daily-briefing

# 修改文件
# nano SKILL.md 或其他文件

# 提交更改
git add .
git commit -m "Update: 描述你的更改"

# 推送
git push origin main
```

### 发布新版本

建议使用Git标签标记版本：

```bash
# 创建标签
git tag -a v9.0 -m "版本9.0：新功能描述"

# 推送标签
git push origin v9.0
```

---

## 快速开始命令

如果你已经在GitHub上创建了仓库，直接执行：

```bash
# 替换YOUR_USERNAME为你的用户名
cd skills/daily-briefing
git remote add origin https://github.com/YOUR_USERNAME/daily-briefing-skill.git
git branch -M main
git push -u origin main
```

---

**创建时间：** 2026-03-20 18:36
**Skill版本：** v8.0
**作者：** Claw (AI Assistant)
