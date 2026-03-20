---
name: daily-briefing
description: Automated daily briefing system for low-altitude economy and urban renewal topics. Collects news from NewsData.io and government websites, scores articles, and pushes to Feishu via interactive cards. Includes self-check retry mechanism to avoid API delays. Use when needing daily curated news feeds on specific topics.
---

# Daily Briefing - Automated News Collection & Push

## Overview

This skill provides a fully automated daily briefing system that:
- Collects news from multiple sources (NewsData.io API + government websites)
- Classifies articles by topic (low-altitude economy, urban renewal)
- Scores articles based on recency, authority, and relevance
- Filters high-quality articles (≥60 points)
- Tracks push history to avoid duplicates
- Pushes to Feishu via interactive cards
- Implements self-check retry mechanism to handle API delays

## Quick Start

### 1. Initial Setup

Copy configuration files to workspace:

```bash
cp scripts/config.example.json ~/.openclaw/daily-briefing/config.json
```

Edit `~/.openclaw/daily-briefing/config.json` with your settings:

```json
{
  "keywords": {
    "low_altitude": ["低空经济", "低空飞行", "无人机", "UAV", "eVTOL"],
    "urban_renewal": ["城市更新", "城市改造", "老旧小区改造", "城市规划"]
  },
  "api_keys": {
    "newsdata": "your_newsdata_api_key_here"
  },
  "feishu": {
    "user_id": "ou_xxxxxxxxxxxx"
  },
  "retry": {
    "max_retries": 5,
    "interval_seconds": 3600
  }
}
```

### 2. Run Daily Briefing

```bash
cd skills/daily-briefing/scripts
python daily_report_runner_v8.py
```

### 3. Configure Automation (Heartbeat)

Add to `HEARTBEAT.md`:

```markdown
## Daily Briefing Check

每次heartbeat时执行：

1. 读取 `memory/daily-briefing-state.json` 获取 `lastRunDate`
2. 如果 `lastRunDate` 不等于当前日期：
   - 运行脚本：`skills/daily-briefing/scripts/daily_report_runner_v8.py`
   - 完成后更新 `lastRunDate` 为当前日期
```

## Architecture

### Data Collection

**NewsData.io API** (`collect_integrated_sources_v8.py`)
- Searches by keywords (4 keywords per topic)
- Implements self-check retry mechanism
- Generates fingerprint for deduplication
- Filters and scores articles

**Government Crawler** (`gov_crawler_v2.py`)
- Scrapes official websites (CAAC, MOHURD, NDRC, etc.)
- Extracts article metadata
- Classifies by relevance to topics

### Scoring Algorithm

Composite score = Time (40%) + Authority (35%) + Relevance (25%)

**Time Weight:**
- Within 1 day: 40 points
- Within 3 days: 35 points
- Within 7 days: 30 points
- Within 14 days: 20 points
- Older: 10 points

**Authority Weight:**
- Government websites: 35 points
- Ministries: 33 points
- Official media: 30 points
- News API: 25 points
- General: 15 points

**Relevance Weight:**
- Core keyword match: 25 points
- Secondary keyword match: 18-22 points
- Weak match: 5-15 points

### Push Mechanism

**Feishu Cards** (`daily_report_runner_v8.py`)
- Interactive card format with markdown links
- Grouped by topic (low-altitude economy, urban renewal)
- Includes score, source, and publication time
- Supports direct link clicking

**Push History** (`push_history_manager.py`)
- Tracks all pushed articles by URL hash
- Prevents duplicate pushes
- Maintains statistics by date

### Self-Check Retry System

The v8 collection script implements intelligent retry:

1. **Fingerprint Comparison**
   - Generates unique hash from article URLs
   - Compares with previous search cache

2. **Automatic Retry**
   - If results identical: wait 1 hour, retry
   - Maximum 5 retries
   - Records retry history for debugging

3. **Cache Management**
   - Stores fingerprint in `data/wechat_trending/search_cache/`
   - Keeps last 10 search attempts
   - Auto-cleanup old records

## File Structure

```
daily-briefing/
├── SKILL.md                        # This file
├── scripts/
│   ├── daily_report_runner_v8.py      # Main orchestrator
│   ├── collect_integrated_sources_v8.py # Data collection with retry
│   ├── gov_crawler_v2.py             # Government website crawler
│   └── push_history_manager.py        # Push history tracking
├── references/
│   ├── configuration.md               # Config file template
│   └── troubleshooting.md            # Common issues and solutions
└── assets/
    └── README.md                    # Deployment guide
```

## Configuration

### NewsData.io API Key

Get your API key at https://newsdata.io/

Add to `~/.openclaw/openclaw.json`:

```json
{
  "channels": {
    "feishu": {
      "appId": "cli_xxxxx",
      "appSecret": "xxxxx"
    }
  }
}
```

### Retry Mechanism

Edit `collect_integrated_sources_v8.py`:

```python
MAX_RETRIES = 5        # Maximum retry attempts
RETRY_INTERVAL = 3600   # Retry interval in seconds (1 hour)
ENABLE_RETRY = True      # Enable/disable retry mechanism
```

### Score Threshold

Edit `daily_report_runner_v8.py`:

```python
SCORE_THRESHOLD = 60  # Only push articles ≥ 60 points
```

## Workflow

1. **Data Collection** (with retry)
   - Search NewsData.io by keywords
   - Crawl government websites
   - Deduplicate by URL and title

2. **Classification & Scoring**
   - Classify by topic (low-altitude economy, urban renewal)
   - Calculate composite score
   - Filter low-score articles (< 60)

3. **Merge Sources**
   - Combine NewsData.io and government data
   - Keep highest-scoring version per article

4. **Filter & Push**
   - Remove already-pushed articles
   - Generate Feishu cards
   - Update push history

## Advanced Features

### Customizing Topics

Edit keyword lists in `collect_integrated_sources_v8.py`:

```python
KEYWORDS_LOW_ALTITUDE = [
    "低空经济", "低空飞行", "无人机", "UAV", "eVTOL",
    "城市空中交通", "UAM", "低空旅游", "低空物流", "飞行汽车"
]

KEYWORDS_URBAN_RENEWAL = [
    "城市更新", "城市改造", "老旧小区改造", "城市规划",
    "旧城改造", "城市升级", "城中村改造", "城市设计"
]
```

### Adding New Data Sources

1. Create collector function in `collect_integrated_sources_v8.py`
2. Implement article format: `{'title', 'link', 'publish_time', 'source', 'summary'}`
3. Add to `collect_all()` method
4. Update data sources in results

### Debugging

Enable verbose logging:

```bash
# Collect with retry logs
python scripts/collect_integrated_sources_v8.py

# Run full pipeline
python scripts/daily_report_runner_v8.py
```

Check log files:
- `data/wechat_trending/search_cache/newsdata_cache.json` - Search fingerprints
- `data/push_history.json` - Push history
- `data/wechat_trending/briefing_v8_0_*.txt` - Generated briefings

## Troubleshooting

### Issue: No articles collected

**Solution:**
1. Check NewsData.io API key validity
2. Verify keyword selection
3. Check network connectivity
4. Review error logs in collection script

### Issue: Feishu push fails

**Solution:**
1. Verify app credentials in `~/.openclaw/openclaw.json`
2. Check user_id format (should be `ou_xxx`)
3. Test Feishu API manually: `python scripts/test_feishu_push.py`
4. Review card format (must use `lark_md` for links)

### Issue: Duplicate articles pushed

**Solution:**
1. Check `push_history.json` for existing entries
2. Verify URL hashing in `push_history_manager.py`
3. Clear history if needed: `rm data/push_history.json`

### Issue: Retry mechanism not working

**Solution:**
1. Check cache file permissions
2. Verify `RETRY_INTERVAL` is not too short
3. Review search history in cache file
4. Ensure `ENABLE_RETRY = True`

## Performance

- **Collection time**: 1-5 minutes (depending on retry)
- **Total pipeline time**: 5-10 minutes
- **API calls**: ~40 per run (4 keywords × 10 results)
- **Storage**: ~10MB (cache + history)

## Best Practices

1. **Schedule timing**: Run during off-peak hours (e.g., 9 AM or 6 PM)
2. **Monitor retries**: Check retry history to identify API delays
3. **Regular cleanup**: Clear old cache files monthly
4. **Validate scores**: Review scoring algorithm quarterly
5. **Backup history**: Keep `push_history.json` backups

## References

For detailed configuration, see:
- [configuration.md](references/configuration.md) - Full config reference
- [troubleshooting.md](references/troubleshooting.md) - Common issues

## Version History

- **v8.0**: Added self-check retry mechanism, fixed Feishu card format
- **v7.0**: Improved classification and scoring algorithm
- **v6.0**: Added government website crawler
- **v5.0**: Initial version with NewsData.io integration
