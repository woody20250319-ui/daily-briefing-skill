# Daily Briefing - Deployment Guide

## Prerequisites

### System Requirements

- **Python**: 3.8 or higher
- **OS**: Windows, Linux, or macOS
- **Network**: Internet access for APIs
- **Disk Space**: 50MB minimum
- **OpenClaw**: Installed and configured

### Python Dependencies

```bash
pip install requests
pip install beautifulsoup4
pip install lxml
```

Or install all at once:

```bash
pip install -r requirements.txt
```

Create `requirements.txt`:

```
requests>=2.28.0
beautifulsoup4>=4.12.0
lxml>=4.9.0
```

## Installation

### 1. Clone or Download Skill

**Option A: Copy from existing workspace:**

```bash
# If skill is in local OpenClaw workspace
cp -r skills/daily-briefing ~/.openclaw/skills/daily-briefing
```

**Option B: Clone from GitHub:**

```bash
# After pushing to GitHub
git clone https://github.com/your-username/daily-briefing-skill.git ~/.openclaw/skills/daily-briefing
```

**Option C: Manual Download:**

```bash
# Download .skill file
wget https://github.com/your-username/daily-briefing-skill/releases/latest/download/daily-briefing.skill

# Unpack to skills directory
cd ~/.openclaw/skills
unzip daily-briefing.skill
```

### 2. Configure Feishu Integration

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

### 3. Set Up Data Directory

```bash
# Create data directory
mkdir -p ~/.openclaw/agents/daily-briefing/data
mkdir -p ~/.openclaw/agents/daily-briefing/data/wechat_trending
mkdir -p ~/.openclaw/agents/daily-briefing/data/gov_articles
mkdir -p ~/.openclaw/agents/daily-briefing/data/wechat_trending/search_cache
```

### 4. Configure Heartbeat (Optional)

Add to `HEARTBEAT.md` in workspace:

```markdown
## Daily Briefing Check

每次heartbeat时执行：

1. 读取 `memory/daily-briefing-state.json`
2. 获取当前日期（格式：YYYY-MM-DD）
3. 如果 `lastRunDate` 不等于当前日期：
   - 运行脚本：`~/.openclaw/skills/daily-briefing/scripts/daily_report_runner_v8.py`
   - 完成后更新 `lastRunDate` 为当前日期
```

Or use system cron:

**Linux/macOS:**
```bash
# Edit crontab
crontab -e

# Add line (run at 9:00 AM daily)
0 9 * * * cd ~/.openclaw && python skills/daily-briefing/scripts/daily_report_runner_v8.py >> logs/briefing.log 2>&1
```

**Windows:**
```powershell
# Create scheduled task
schtasks /create /tn "DailyBriefing" /tr "09:00" /sc daily /st 09:00 /ri 1 \
  /ru SYSTEM /f \
  /cmd "python C:\Users\YourUser\.openclaw\skills\daily-briefing\scripts\daily_report_runner_v8.py"
```

## Verification

### Test Collection

```bash
cd ~/.openclaw/skills/daily-briefing/scripts
python collect_integrated_sources_v8.py
```

Expected output:
```
[数据源] NewsData.io (启用自检重试)
  正在搜索: 低空经济 (最多10篇)
  [成功] 找到 10 篇文章
...
[统计] 分类完成:
  低空经济: 2 篇 -> 2 篇 (≥40分)
  城市更新: 0 篇 -> 0 篇 (≥40分)
✅ 数据已保存: enhanced_v8_20260320_091230.json
```

### Test Feishu Push

```bash
cd ~/.openclaw/skills/daily-briefing/scripts
python test_feishu_push.py
```

Expected: Feishu notification with test message

### Test Full Pipeline

```bash
cd ~/.openclaw/skills/daily-briefing/scripts
python daily_report_runner_v8.py
```

Expected:
1. Data collection completes
2. Government crawler runs
3. Data merged and scored
4. Briefing generated
5. Feishu push succeeds

Check:
- `~/.openclaw/agents/daily-briefing/data/wechat_trending/briefing_v8_0_*.txt`
- Feishu notification received

## Deployment Scenarios

### Scenario 1: Personal Desktop

**Setup:**
```bash
# Install to local OpenClaw
cp -r daily-briefing ~/.openclaw/skills/

# Run manually
cd ~/.openclaw/skills/daily-briefing/scripts
python daily_report_runner_v8.py
```

**Automation:**
- Use system cron or Task Scheduler
- Configure heartbeat in HEARTBEAT.md

### Scenario 2: VPS Server

**Setup:**
```bash
# SSH to server
ssh user@server

# Install Python dependencies
pip install requests beautifulsoup4 lxml

# Clone skill
git clone https://github.com/your-username/daily-briefing-skill.git ~/.openclaw/skills/daily-briefing

# Configure
nano ~/.openclaw/openclaw.json

# Add to crontab
crontab -e
# Add: 0 9 * * * cd ~/.openclaw && python skills/daily-briefing/scripts/daily_report_runner_v8.py
```

**Monitoring:**
```bash
# View logs
tail -f ~/.openclaw/agents/daily-briefing/logs/briefing.log

# Check disk space
df -h ~/.openclaw/agents/daily-briefing

# Monitor process
ps aux | grep daily_report_runner
```

### Scenario 3: Docker Container

**Dockerfile:**
```dockerfile
FROM python:3.9-slim

WORKDIR /app

# Install dependencies
RUN pip install requests beautifulsoup4 lxml

# Copy skill
COPY daily-briefing /app/

# Create data directories
RUN mkdir -p /app/data

# Run daily
CMD ["python", "scripts/daily_report_runner_v8.py"]
```

**Build and Run:**
```bash
# Build image
docker build -t daily-briefing:latest .

# Run container
docker run -d \
  -v /path/to/config:/app/.openclaw \
  -v /path/to/data:/app/data \
  --name daily-briefing \
  daily-briefing:latest
```

### Scenario 4: Kubernetes

**deployment.yaml:**
```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: daily-briefing
spec:
  replicas: 1
  selector:
    matchLabels:
      app: daily-briefing
  template:
    metadata:
      labels:
        app: daily-briefing
    spec:
      containers:
      - name: daily-briefing
        image: daily-briefing:latest
        env:
        - name: TZ
          value: "Asia/Shanghai"
        volumeMounts:
        - name: config
          mountPath: /app/.openclaw
        - name: data
          mountPath: /app/data
      volumes:
      - name: config
        configMap:
          name: daily-briefing-config
      - name: data
        persistentVolumeClaim:
          claimName: daily-briefing-data
```

**CronJob for scheduling:**
```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: daily-briefing
spec:
  schedule: "0 9 * * *"  # 9:00 AM daily
  jobTemplate:
    spec:
      template:
        spec:
          containers:
          - name: daily-briefing
            image: daily-briefing:latest
```

## Monitoring

### Log Files

```bash
# Collection logs
tail -f ~/.openclaw/agents/daily-briefing/data/wechat_trending/search_cache/newsdata_cache.json

# Push history
tail -f ~/.openclaw/agents/daily-briefing/data/push_history.json

# Generated briefings
ls -lh ~/.openclaw/agents/daily-briefing/data/wechat_trending/briefing_v8_0_*.txt
```

### Health Checks

```bash
# Create health check script
cat > health_check.sh << 'EOF'
#!/bin/bash
# Check if briefing ran today
state_file="/.openclaw/agents/daily-briefing/data/state.json"
last_run=$(jq -r '.lastRunDate' $state_file)
today=$(date +%Y-%m-%d)

if [ "$last_run" != "$today" ]; then
  echo "WARNING: Briefing not run today (last: $last_run, today: $today)"
  exit 1
else
  echo "OK: Briefing run today"
  exit 0
fi
EOF

chmod +x health_check.sh

# Run check
./health_check.sh
```

### Performance Metrics

```bash
# Track API usage
echo "Daily API calls:" $(grep "API call" logs/briefing.log | wc -l)

# Track push success
echo "Successful pushes:" $(grep "推送成功" logs/briefing.log | wc -l)

# Track processing time
grep "⏰" logs/briefing.log | tail -1
```

## Backup and Recovery

### Backup Strategy

```bash
# Daily backup
cat > backup.sh << 'EOF'
#!/bin/bash
backup_dir="backups/$(date +%Y%m%d)"
mkdir -p $backup_dir

# Backup data
cp -r ~/.openclaw/agents/daily-briefing/data $backup_dir/

# Backup config
cp ~/.openclaw/openclaw.json $backup_dir/

# Keep last 7 days
find backups -type d -mtime +7 -exec rm -rf {} \;
EOF

chmod +x backup.sh

# Add to crontab (run at 23:00)
0 23 * * * /path/to/backup.sh
```

### Disaster Recovery

```bash
# If data corrupted
restore_backup.sh << 'EOF'
#!/bin/bash
# Find latest backup
latest=$(ls -t backups/ | head -1)

# Restore data
rm -rf ~/.openclaw/agents/daily-briefing/data/*
cp -r backups/$latest/* ~/.openclaw/agents/daily-briefing/data/

echo "Restored from: $latest"
EOF

chmod +x restore_backup.sh
```

## Security

### API Key Protection

```bash
# Never commit API keys
echo "*.key" >> .gitignore
echo "openclaw.json" >> .gitignore

# Use environment variables in production
export NEWSDATA_API_KEY="your_key_here"

# Update script to read from env
import os
NEWSDATA_API_KEY = os.getenv('NEWSDATA_API_KEY')
```

### Push History Privacy

```python
# Encrypt sensitive history
from cryptography.fernet import Fernet

key = Fernet.generate_key()
cipher = Fernet(key)

# Encrypt before saving
encrypted_data = cipher.encrypt(json.dumps(history).encode())
```

## Updates and Maintenance

### Updating the Skill

```bash
# Pull latest changes
cd ~/.openclaw/skills/daily-briefing
git pull origin main

# Or manually replace files
cp -r /new/daily-briefing/* ~/.openclaw/skills/daily-briefing/

# Test after update
python scripts/daily_report_runner_v8.py
```

### Maintenance Tasks

**Weekly:**
- Review logs for errors
- Check API usage
- Verify push success rate

**Monthly:**
- Clean old cache files
- Backup data directory
- Review and update keywords

**Quarterly:**
- Review scoring algorithm
- Update API documentation references
- Evaluate performance metrics

## Support

### Contact Channels

- **Documentation**: See SKILL.md and references/
- **Issues**: Report bugs via GitHub issues
- **Community**: Check OpenClaw Discord/community

### Getting Help

1. Check logs: `cat logs/briefing.log`
2. Test components individually
3. Verify configuration
4. Review troubleshooting guide
5. Open GitHub issue with details

---

**Last Updated:** 2026-03-20
**Version:** v8.0
