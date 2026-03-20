# Daily Briefing Skill

Automated daily briefing system for low-altitude economy and urban renewal topics with self-check retry mechanism and Feishu integration.

## Features

- **Multi-source Collection**: NewsData.io API + 8 government websites
- **Intelligent Scoring**: Time (40%) + Authority (35%) + Relevance (25%)
- **Self-check Retry**: Automatic retry when API results are unchanged (up to 5 attempts)
- **Deduplication**: URL-based fingerprint matching
- **Feishu Integration**: Interactive card messages with markdown links
- **Push History**: Tracks all sent articles to prevent duplicates
- **Configurable**: Customizable keywords, scores, retry settings

## Quick Start

### 1. Install

```bash
# Copy to OpenClaw skills directory
cp -r daily-briefing ~/.openclaw/skills/daily-briefing

# Install dependencies
pip install -r daily-briefing/requirements.txt
```

### 2. Configure Feishu

Edit `~/.openclaw/openclaw.json`:

```json
{
  "channels": {
    "feishu": {
      "appId": "cli_a17cd2bc5752004",
      "appSecret": "8iJjXeXJ0pL5jWl3lP8c4bVgXaJ8jX",
      "user_id": "ou_8cf354bf540a10b691f8500de8d1f64c"
    }
  }
}
```

### 3. Run

```bash
cd ~/.openclaw/skills/daily-briefing/scripts
python daily_report_runner_v8.py
```

### 4. Automate (Optional)

Add to `HEARTBEAT.md`:

```markdown
## Daily Briefing Check

每次heartbeat时执行：
1. 读取 `memory/daily-briefing-state.json`
2. 如果 `lastRunDate` 不等于今天：
   - 运行 `skills/daily-briefing/scripts/daily_report_runner_v8.py`
   - 更新 `lastRunDate`
```

## Architecture

```
daily-briefing/
├── SKILL.md                      # Main skill documentation
├── scripts/
│   ├── daily_report_runner_v8.py      # Orchestrator (main)
│   ├── collect_integrated_sources_v8.py # Data collection with retry
│   ├── gov_crawler_v2.py             # Government crawler
│   ├── push_history_manager.py        # History tracking
│   └── test_feishu_push.py          # Feishu test script
├── references/
│   ├── configuration.md               # Full config reference
│   └── troubleshooting.md            # Common issues and solutions
├── assets/
│   └── README.md                    # Deployment guide
└── requirements.txt                 # Python dependencies
```

## Workflow

```
1. Data Collection (with retry)
   ├─ NewsData.io API (search by keywords)
   ├─ Government websites (scrape CAAC, MOHURD, etc.)
   └─ Self-check: compare with cache, retry if same

2. Classification & Scoring
   ├─ Classify by topic (low-altitude economy, urban renewal)
   ├─ Calculate composite score
   └─ Filter low-score articles (< 60 points)

3. Merge & Filter
   ├─ Merge NewsData.io + government data
   ├─ Remove duplicates (URL-based)
   └─ Filter out already-pushed articles

4. Push to Feishu
   ├─ Generate interactive cards
   ├─ Send by topic grouping
   └─ Update push history
```

## Data Sources

### NewsData.io
- Keywords: 4 per topic (8 total)
- Max results: 10 per keyword (80 max)
- Rate limit: 500 requests/day (free tier)

### Government Websites
- CAAC (Civil Aviation)
- MOHURD (Housing)
- NDRC (Development)
- State Council
- MIIT (Industry)
- MOT (Transport)
- MNR (Resources)
- Statistics Bureau

## Scoring Algorithm

**Composite Score = Time (40%) + Authority (35%) + Relevance (25%)**

| Factor | Weight | Description |
|--------|--------|-------------|
| Time | 40% | 1 day=40, 3 days=35, 7 days=30, 14 days=20, older=10 |
| Authority | 35% | Gov=35, Ministries=33, Official Media=30, API=25, General=15 |
| Relevance | 25% | Core keyword=25, Secondary=18-22, Weak=5-15 |

**Threshold**: Only push articles with score ≥ 60

## Self-Check Retry Mechanism

### How It Works

1. **Fingerprint Generation**: Create unique hash from article URLs
2. **Cache Comparison**: Compare with previous search cache
3. **Automatic Retry**: If identical, wait 1 hour and retry
4. **Max Retries**: Stop after 5 attempts
5. **Fallback**: Use current results if all retries fail

### Benefits

- Avoids API delays (NewsData.io sometimes returns stale data)
- Ensures fresh content is collected
- Reduces duplicate articles
- Logs retry history for debugging

### Configuration

Edit `collect_integrated_sources_v8.py`:

```python
MAX_RETRIES = 5        # Maximum retry attempts
RETRY_INTERVAL = 3600   # Wait time in seconds (1 hour)
ENABLE_RETRY = True      # Enable/disable mechanism
```

## Feishu Card Format

### Structure

```python
{
    "config": {"wide_screen_mode": True},
    "header": {
        "template": "blue",
        "title": {"content": "📊 每日简报 - 低空经济 (2026年03月20日)", "tag": "plain_text"}
    },
    "elements": [
        {
            "tag": "div",
            "text": {
                "tag": "lark_md",
                "content": "**[万丰奥威:铝镁合金](url)**\n📊 评分: 90分"
            }
        },
        {"tag": "hr"},
        ...
    ]
}
```

### Important Notes

- ✅ Use `lark_md` format for clickable links
- ❌ Do NOT use `action` buttons in `extra` (not supported)
- ✅ Limit to 8 articles per card
- ✅ Add separator (`hr`) between articles

## Customization

### Add New Topics

1. Add keywords to `collect_integrated_sources_v8.py`:

```python
KEYWORDS_AI = [
    "人工智能", "AI", "大模型", "机器学习",
    "深度学习", "自然语言处理"
]
```

2. Add scoring logic:

```python
if topic == 'AI':
    core_keywords = ['人工智能', 'AI', '大模型']
    # ... rest of logic
```

3. Update Feishu card generation:

```python
# In daily_report_runner_v8.py
if ai_articles:
    card_title = f"📊 每日简报 - AI ({date_str})"
    send_feishu_card_message(access_token, user_id, card_title, ai_articles)
```

### Add New Data Sources

1. Create collector in `collect_integrated_sources_v8.py`:

```python
def collect_rss(self, rss_url, limit=20):
    """Collect from RSS feed"""
    import feedparser
    feed = feedparser.parse(rss_url)
    articles = []
    for entry in feed.entries[:limit]:
        article = {
            "title": entry.title,
            "link": entry.link,
            "publish_time": entry.published,
            "summary": entry.summary,
            "source": "RSS",
            "data_source_type": "rss"
        }
        articles.append(article)
    return articles
```

2. Add to `collect_all()`:

```python
rss_articles = self.collect_rss("https://example.com/rss.xml")
all_articles.extend(rss_articles)
```

## Troubleshooting

### Common Issues

**No articles collected:**
- Check NewsData.io API key
- Verify keyword lists
- Test network connectivity

**Feishu push fails:**
- Verify credentials in `~/.openclaw/openclaw.json`
- Check user_id format (`ou_xxx`)
- Review card format (use `lark_md`)

**Retry not working:**
- Check cache file permissions
- Verify `ENABLE_RETRY = True`
- Review retry history in cache

**Duplicate pushes:**
- Check push history for corruption
- Verify URL hashing
- Clear history if needed

See [references/troubleshooting.md](references/troubleshooting.md) for detailed solutions.

## Documentation

- **[SKILL.md](SKILL.md)** - Main usage guide
- **[references/configuration.md](references/configuration.md)** - Full config reference
- **[references/troubleshooting.md](references/troubleshooting.md)** - Common issues
- **[assets/README.md](assets/README.md)** - Deployment guide

## Performance

- **Collection time**: 1-5 minutes (with retry)
- **Total pipeline**: 5-10 minutes
- **API calls**: ~40 per run
- **Storage**: ~10MB (cache + history)

## Version History

- **v8.0** (2026-03-20):
  - Added self-check retry mechanism
  - Fixed Feishu card format (use `lark_md`)
  - Improved fingerprint comparison
  - Added search cache management

- **v7.0**:
  - Improved classification logic
  - Enhanced scoring algorithm
  - Added negative keyword filtering

- **v6.0**:
  - Added government website crawler
  - Integrated 8 government data sources

- **v5.0**:
  - Initial version
  - NewsData.io integration
  - Basic Feishu push

## License

This skill is part of the OpenClaw ecosystem and follows OpenClaw's licensing terms.

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Test thoroughly
5. Submit a pull request

## Support

- **Issues**: Report via GitHub issues
- **Documentation**: See references/ folder
- **Community**: OpenClaw Discord

---

**Created by:** Claw (AI Assistant)
**Date:** 2026-03-20
**Version:** 8.0
