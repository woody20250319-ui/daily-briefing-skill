# Daily Briefing - Troubleshooting Guide

## Common Issues

### Issue 1: No Articles Collected

**Symptoms:**
```
[去重] 去重前: 0 篇
[去重] 去重后: 0 篇
[统计] 分类完成:
  低空经济: 0 篇
  城市更新: 0 篇
```

**Causes:**
1. NewsData.io API key invalid or expired
2. Network connectivity issues
3. Keywords too restrictive
4. Government websites blocked or changed structure

**Solutions:**

**Check API Key:**
```bash
# Test API key directly
curl "https://newsdata.io/api/1/news?apikey=YOUR_KEY&q=test&language=zh&size=1"
```

Expected output:
```json
{
  "status": "success",
  "totalResults": 1,
  "results": [...]
}
```

**Verify Keywords:**
- Check `KEYWORDS_LOW_ALTITUDE` and `KEYWORDS_URBAN_RENEWAL`
- Ensure keywords are in Chinese
- Test with broader keywords (e.g., "无人机" vs specific terms)

**Debug Network:**
```bash
# Test NewsData.io connectivity
ping newsdata.io

# Test government sites
ping www.caac.gov.cn
```

**Check Logs:**
```bash
# View collection logs
python scripts/collect_integrated_sources_v8.py 2>&1 | tee collection.log

# Search for errors
grep -i error collection.log
grep -i fail collection.log
```

### Issue 2: Feishu Push Fails

**Symptoms:**
```
✅ 飞书配置已加载
   App ID: cli_a917cd...
  警告: 卡片消息发送失败: Failed to create card content
```

**Causes:**
1. Invalid Feishu credentials
2. Wrong user_id format
3. Card format errors (e.g., `action` in `extra`)

**Solutions:**

**Verify Credentials:**
```json
// ~/.openclaw/openclaw.json
{
  "channels": {
    "feishu": {
      "appId": "cli_a17cd2bc5752004",
      "appSecret": "8iJjXeXJ0pL5jWl3lP8c4bVgXaJ8jX"
    }
  }
}
```

Check:
- `appId` starts with `cli_`
- `appSecret` is 64 characters
- Both are from same app

**Test Access Token:**
```bash
python -c "
import requests, json
config = json.load(open('C:/Users/YourUser/.openclaw/openclaw.json'))
feishu = config['channels']['feishu']
resp = requests.post('https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal',
    json={'app_id': feishu['appId'], 'app_secret': feishu['appSecret']})
print(json.dumps(resp.json(), indent=2))
"
```

Expected:
```json
{
  "code": 0,
  "tenant_access_token": "t-g1043kgC...",
  "expire": 1710...
}
```

**Check User ID:**
- Must be open_id format: `ou_xxxxxxxxxxxx`
- Can get from Feishu app profile
- Or use `/open_id` command in any bot

**Fix Card Format:**

**Incorrect (v7):**
```python
element["extra"] = {
    "tag": "action",  # ❌ Not supported in div
    "actions": [...]
}
```

**Correct (v8):**
```python
element["text"] = {
    "tag": "lark_md",
    "content": "**[Title](url)**"  # ✅ Markdown link
}
```

**Test Push:**
```bash
cd scripts
python test_feishu_push.py
```

### Issue 3: Duplicate Articles Pushed

**Symptoms:**
- Same article appears multiple times
- Push history grows unnecessarily
- User complaints about duplicates

**Causes:**
1. Push history corruption
2. Different URLs for same content
3. Hash collisions

**Solutions:**

**Check Push History:**
```bash
# View push history
cat data/push_history.json | python -m json.tool

# Count duplicates
cat data/push_history.json | python -c "
import json, sys
data = json.load(sys.stdin)
links = [a['link'] for a in data['pushed_articles']]
print(f'Total: {len(links)}')
print(f'unique: {len(set(links))}')
"
```

**Clear History (if needed):**
```bash
# Backup first
cp data/push_history.json data/push_history.backup.json

# Clear
echo '{"version": "v1.0", "pushed_articles": [], "stats": {"total_pushed": 0, "by_date": {}}}' > data/push_history.json
```

**Fix Hash Algorithm:**
```python
# In push_history_manager.py
def _generate_article_key(self, article: Dict) -> str:
    link = article.get('link', '').strip()
    if link:
        # Remove query parameters
        link_clean = link.split('?')[0].split('#')[0]
        return f"link:{link_clean}"

    # Fallback to title
    title = article.get('title', '').strip()
    if title:
        # Normalize: remove spaces, lowercase
        title_clean = ''.join(c for c in title if c.isalnum()).lower()
        return f"title:{title_clean}|source:{article.get('source', '')}"
```

### Issue 4: Retry Mechanism Not Working

**Symptoms:**
```
[自检] 与上次搜索结果完全相同
[使用] 使用当前收集的 27 篇文章
# No retry happens
```

**Causes:**
1. Cache file corrupted
2. Retry disabled in config
3. Retry interval too short
4. Fingerprint mismatch

**Solutions:**

**Check Cache File:**
```bash
# View cache
cat data/wechat_trending/search_cache/newsdata_cache.json | python -m json.tool

# Verify fingerprint structure
# Should contain:
# {
#   "fingerprint": {
#     "0c233c00476c4185": {
#       "link": "http://...",
#       "title": "..."
#     }
#   }
# }
```

**Clear Cache:**
```bash
# Remove cache
rm data/wechat_trending/search_cache/newsdata_cache.json

# Retry will create new cache
python scripts/collect_integrated_sources_v8.py
```

**Verify Retry Config:**
```python
# In collect_integrated_sources_v8.py
ENABLE_RETRY = True      # Must be True
MAX_RETRIES = 5        # Must be > 0
RETRY_INTERVAL = 3600   # Must be > 0
```

**Test Retry:**
```bash
# Run twice quickly
python scripts/collect_integrated_sources_v8.py
python scripts/collect_integrated_sources_v8.py

# Should see:
# 第 1 次尝试
# [自检] 与上次搜索结果完全相同
# ⚠️ 搜索结果未更新，等待 1 小时后重试...
```

**Adjust for Testing:**
```python
# For quick testing, reduce interval
MAX_RETRIES = 2
RETRY_INTERVAL = 10  # 10 seconds
```

### Issue 5: Classification Errors

**Symptoms:**
- Articles in wrong topic
- Low relevance scores
- Important articles filtered out

**Causes:**
1. Keyword lists outdated
2. Classification logic too strict
3. Negative keywords too aggressive

**Solutions:**

**Review Classification:**
```python
# Test article classification
test_article = {
    'title': '万丰奥威:铝镁合金应用于低空飞行器领域',
    'summary': '应用领域包括汽车、轨道交通、海工装备、低空飞行器等',
    'keywords': ['低空经济']
}

topic = classify_article(test_article)
score = calculate_article_score(test_article, topic)
print(f'Topic: {topic}, Score: {score}')
```

**Update Keywords:**
```python
# In collect_integrated_sources_v8.py
KEYWORDS_LOW_ALTITUDE = [
    # Add new terms
    "飞行汽车", "空中出租车", "eVTOL",
    # Remove outdated terms
    # "低空经济理论"  # Too specific
]
```

**Adjust Scoring:**
```python
# In calculate_article_score(), tune weights
# Increase time weight for fresh news
if days_old <= 1:
    time_score = 45  # Was 40

# Reduce relevance penalty
if not matches:
    relevance = 10  # Was 5
```

### Issue 6: Government Crawler Fails

**Symptoms:**
```
[开始] 爬取 发改委
  [警告] 未找到任何列表元素
[爬取完成]
   总文章数: 0
```

**Causes:**
1. Website structure changed
2. Access blocked (403/404)
3. JavaScript-rendered content
4. Rate limiting

**Solutions:**

**Manual Test:**
```bash
# Check if site is accessible
curl -I https://www.ndrc.gov.cn/xxgk/jd/

# View HTML structure
curl https://www.ndrc.gov.cn/xxgk/jd/ | grep -i "news-list"
```

**Update Selectors:**
```python
# In gov_crawler_v2.py
# Old selector (broke)
"list_selector": ".news-list-item"

# New selector (works)
"list_selector": "div.news-list > div.item"
```

**Handle Dynamic Content:**
```python
# For JS-rendered sites, use Selenium
from selenium import webdriver

driver = webdriver.Chrome()
driver.get(url)
html = driver.page_source
driver.quit()
```

**Add Retry Logic:**
```python
# Add retry for failed crawls
for site in GOV_SITES:
    for attempt in range(3):  # 3 retries
        try:
            result = crawl_site(site)
            if result:
                break
        except Exception as e:
            if attempt == 2:
                print(f"[警告] {site['name']} 爬取失败: {e}")
            time.sleep(5)
```

## Performance Issues

### Issue: Collection Too Slow

**Symptoms:**
- Collection takes > 10 minutes
- Too many API calls
- Rate limiting errors

**Solutions:**

**Reduce Keyword Count:**
```python
# Collect fewer keywords
for keyword in keywords[:3]:  # Was [:4]
    # search...
```

**Reduce Results:**
```python
# Fewer results per keyword
params = {
    "size": 5  # Was 10
}
```

**Enable Caching:**
```python
# Add request caching
import requests_cache

session = requests_cache.CachedSession(cache='requests_cache')
session.get(url)  # Auto-cached
```

### Issue: Memory Usage High

**Symptoms:**
- Process uses > 500MB RAM
- Slow performance
- Out of memory errors

**Solutions:**

**Reduce History:**
```python
# Limit push history size
MAX_HISTORY_RECORDS = 100

def cleanup_old_records(self, days=30):
    # Keep only recent records
    cutoff = datetime.now() - timedelta(days=days)
    self.history['pushed_articles'] = [
        r for r in self.history['pushed_articles']
        if datetime.strptime(r['first_pushed_at'], '%Y-%m-%d %H:%M:%S') >= cutoff
    ]
```

**Stream Processing:**
```python
# Process articles in batches
for article in articles[0:50]:
    process(article)
    if article_index % 50 == 0:
        gc.collect()  # Force garbage collection
```

## Debug Mode

### Enable Verbose Logging

```python
# Add to scripts
import logging

logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s [%(levelname)s] %(message)s',
    handlers=[logging.FileHandler('debug.log')]
)

logger = logging.getLogger(__name__)
logger.debug(f"Article: {article}")
```

### Test Individual Components

```bash
# Test data collection
python scripts/collect_integrated_sources_v8.py

# Test crawler
python scripts/gov_crawler_v2.py

# Test push
python scripts/test_feishu_push.py

# Test full pipeline
python scripts/daily_report_runner_v8.py
```

### Monitor API Usage

```bash
# Check NewsData.io dashboard
# Visit: https://newsdata.io/dashboard

# Or add logging to script
logger.info(f"API call: {keyword}, results: {len(results)}")

# Count daily calls
grep "API call" debug.log | wc -l
```

## Emergency Recovery

### Full Reset

If system completely broken:

```bash
# 1. Stop any running processes
pkill -f daily_report_runner

# 2. Backup all data
cp -r data data.backup.$(date +%Y%m%d)

# 3. Clear cache and history
rm data/wechat_trending/search_cache/*.json
echo '{"version": "v1.0", "pushed_articles": []}' > data/push_history.json

# 4. Reset state
echo '{"lastRunDate": null}' > memory/daily-briefing-state.json

# 5. Restart with one article
python scripts/daily_report_runner_v8.py
```

### Fallback to Manual Push

If automated push fails:

```bash
# View collected articles
cat data/wechat_trending/briefing_v8_0_*.txt

# Copy relevant articles
# Manually create Feishu message
```

## Support Resources

### Log Locations

- Collection log: `data/wechat_trending/search_cache/newsdata_cache.json`
- Push history: `data/push_history.json`
- Generated briefing: `data/wechat_trending/briefing_v8_0_*.txt`
- Runtime logs: Check stderr/stdout of Python scripts

### Getting Help

1. Check logs for error messages
2. Try reproducing issue with test scripts
3. Verify configuration files
4. Check API dashboards for issues
5. Review this troubleshooting guide

### Known Issues

**NewsData.io Rate Limiting:**
- Symptom: 429 errors
- Solution: Reduce frequency, upgrade plan

**Feishu Card Size Limit:**
- Symptom: Card truncated
- Solution: Limit to 8 articles per card

**Government Site Changes:**
- Symptom: 0 articles from site
- Solution: Update selectors in gov_crawler_v2.py
