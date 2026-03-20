# Daily Briefing - Configuration Reference

## Configuration Files

### 1. OpenClaw Configuration (`~/.openclaw/openclaw.json`)

Main configuration for Feishu integration:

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

#### Getting Feishu Credentials

1. Visit https://open.feishu.cn/app/
2. Create an enterprise application
3. Get `appId` and `appSecret`
4. Find your `user_id` (open_id) from:
   - Feishu app → Profile → Copy Open ID
   - Or: Use `/open_id` command in a Feishu bot

### 2. Daily Briefing Configuration (`collect_integrated_sources_v8.py`)

Edit script variables for customization:

```python
# NewsData.io API
NEWSDATA_API_KEY = "pub_8616c4b50b7540f5ab51fa2cd0bf295c"

# Keywords
KEYWORDS_LOW_ALTITUDE = [
    "低空经济", "低空飞行", "无人机", "UAV", "eVTOL",
    "城市空中交通", "UAM", "低空旅游", "低空物流", "飞行汽车",
    "通用航空", "通航", "低空空域", "低空开放", "低空产业",
]

KEYWORDS_URBAN_RENEWAL = [
    "城市更新", "城市改造", "老旧小区改造", "城市规划",
    "旧城改造", "城市升级", "城中村改造", "城市设计",
    "存量资产", "片区开发", "城市更新基金", "城市更新规划",
]

# Retry Mechanism
MAX_RETRIES = 5
RETRY_INTERVAL = 3600  # seconds (1 hour)
ENABLE_RETRY = True
```

### 3. Scoring Configuration (`daily_report_runner_v8.py`)

```python
# Score Threshold
SCORE_THRESHOLD = 60  # Only push articles ≥ 60 points

# Data Paths
DATA_DIR = "../data"
PUSH_HISTORY_FILE = os.path.join(DATA_DIR, 'push_history.json')
```

## Data Source Configuration

### NewsData.io

**Rate Limits:**
- Free tier: 500 requests/day
- Each keyword search: 1 request
- Typical run: 8 requests (4 low-altitude + 4 urban)

**Best Practices:**
- Cache results for at least 6 hours
- Use retry mechanism to handle delays
- Monitor request count in dashboard

### Government Websites

**Current Sites:**
- CAAC (Civil Aviation): `https://www.caac.gov.cn/XWZX/`
- MOHURD (Housing): `https://www.mohurd.gov.cn/xinwen/`
- NDRC (Development): `https://www.ndrc.gov.cn/xxgk/jd/`
- State Council: `https://www.gov.cn/xinwen/`
- MIIT (Industry): `https://www.miit.gov.cn/xwdt/`
- MOT (Transport): `https://www.mot.gov.cn/xinxijiaoliu/`
- MNR (Resources): `https://www.mnr.gov.cn/xwdt/`
- Statistics: `https://www.stats.gov.cn/sj/`

**Adding New Sites:**

Edit `gov_crawler_v2.py`:

```python
GOV_SITES = [
    {
        "name": "Agency Name",
        "url": "https://agency.gov.cn/news/",
        "list_selector": ".news-item",  # CSS selector for list
        "title_selector": "h2",         # CSS selector for title
        "link_selector": "a",          # CSS selector for link
        "date_selector": ".date",       # CSS selector for date
        "topic_check": lambda html: "keyword" in html  # Topic classifier
    },
    # Add more sites...
]
```

## Feishu Card Configuration

### Card Template

```python
card_content = {
    "config": {"wide_screen_mode": True},
    "header": {
        "template": "blue",
        "title": {"content": title, "tag": "plain_text"}
    },
    "elements": elements
}
```

### Element Types

**Text Element (lark_md):**
```python
{
    "tag": "div",
    "text": {
        "tag": "lark_md",
        "content": "**[Title](url)**\n📊 Score: 90"
    }
}
```

**Separator:**
```python
{"tag": "hr"}
```

**Important:** Use `lark_md` for links, not `action` buttons in `extra`.

## Scheduling Configuration

### Heartbeat Integration

Add to `HEARTBEAT.md` in workspace:

```markdown
## Daily Briefing

每次heartbeat时执行：
1. 读取 `memory/daily-briefing-state.json`
2. 检查 `lastRunDate`
3. 如果不是今天：
   - 运行 `skills/daily-briefing/scripts/daily_report_runner_v8.py`
   - 更新 `lastRunDate`
```

### Cron Schedule (Alternative)

If using system cron:

```bash
# Run daily at 9:00 AM
0 9 * * * cd /path/to/workspace && python skills/daily-briefing/scripts/daily_report_runner_v8.py

# Run daily at 6:00 PM
0 18 * * * cd /path/to/workspace && python skills/daily-briefing/scripts/daily_report_runner_v8.py
```

## Testing Configuration

### Test Data Collection

```bash
cd skills/daily-briefing/scripts
python collect_integrated_sources_v8.py
```

Expected output:
```
[数据源] NewsData.io (启用自检重试)
  正在搜索: 低空经济 (最多10篇)
  [成功] 找到 10 篇文章
...
[统计] 分类完成:
  低空经济: 2 篇
  城市更新: 1 篇
```

### Test Feishu Push

```bash
cd skills/daily-briefing/scripts
python test_feishu_push.py
```

Expected output:
```
1. Getting access token...
   [OK] Token: t-g1043kgC...
2. Sending card message...
   [SUCCESS] 发送成功
   Please check your Feishu!
```

## Environment Variables

Optional environment variables:

```bash
# Override default paths
export DAILY_BRIEFING_DATA_DIR="/custom/path/to/data"
export DAILY_BRIEFING_CACHE_DIR="/custom/path/to/cache"

# Debug mode
export DEBUG=1
```

## Performance Tuning

### Reduce Collection Time

```python
# Fewer keywords per search
MAX_KEYWORDS_PER_TOPIC = 3  # Default: 4

# Fewer results per keyword
MAX_RESULTS_PER_KEYWORD = 5  # Default: 10
```

### Increase Push Reliability

```python
# More retries
MAX_RETRIES = 10  # Default: 5

# Longer retry interval
RETRY_INTERVAL = 7200  # 2 hours (Default: 1 hour)
```

### Reduce Memory Usage

```python
# Clean old cache more frequently
CACHE_RETENTION_DAYS = 7  # Default: 30

# Smaller history
MAX_HISTORY_RECORDS = 50  # Default: unlimited
```

## Security Considerations

### API Keys

- Never commit API keys to git
- Use environment variables or config files
- Add config files to `.gitignore`

### Push History

- Contains user viewing patterns
- Consider encryption for sensitive topics
- Regular cleanup recommended

## Migration

### Upgrading from v7 to v8

1. Backup existing data:
   ```bash
   cp data/push_history.json data/push_history.v7.backup
   ```

2. Replace collection script:
   ```bash
   cp scripts/collect_integrated_sources_v8.py scripts/collect_integrated_sources.py
   ```

3. Test new version:
   ```bash
   python scripts/daily_report_runner_v8.py
   ```

4. Monitor logs for:
   - Retry mechanism activation
   - Cache file creation
   - Feishu push success rate
