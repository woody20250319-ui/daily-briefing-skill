#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
整合数据源收集脚本 - v8.0 (自检重试版)
改进点：
1. 新增自检机制：检测搜索结果是否与上次相同
2. 新增重试机制：结果相同时1小时后重试
3. 记录每次搜索的指纹（URL+标题）
4. 完善日志记录，便于调试
5. 限制最大重试次数，避免无限循环
"""

import sys
import os
import json
import requests
from datetime import datetime, timedelta
import time
import hashlib
from typing import List, Dict, Set

# 设置输出编码
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

# 获取脚本目录
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(os.path.dirname(SCRIPT_DIR), 'data', 'wechat_trending')
CACHE_DIR = os.path.join(DATA_DIR, 'search_cache')
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(CACHE_DIR, exist_ok=True)

# ==================== 配置 ====================

# 低空经济关键词
KEYWORDS_LOW_ALTITUDE = [
    "低空经济", "低空飞行", "无人机", "UAV", "eVTOL",
    "城市空中交通", "UAM", "低空旅游", "低空物流", "飞行汽车",
    "通用航空", "通航", "低空空域", "低空开放", "低空产业",
]

# 城市更新关键词
KEYWORDS_URBAN_RENEWAL = [
    "城市更新", "城市改造", "老旧小区改造", "城市规划",
    "旧城改造", "城市升级", "城中村改造", "城市设计",
    "存量资产", "片区开发", "城市更新基金", "城市更新规划",
]

# API配置
NEWSDATA_API_KEY = "pub_8616c4b50b7540f5ab51fa2cd0bf295c"

# 重试机制配置
MAX_RETRIES = 5  # 最大重试次数
RETRY_INTERVAL = 3600  # 重试间隔（秒），默认1小时
ENABLE_RETRY = True  # 是否启用重试机制


# ==================== 缓存管理 ====================

class SearchCache:
    """搜索结果缓存管理"""

    def __init__(self, cache_dir):
        self.cache_dir = cache_dir
        self.cache_file = os.path.join(cache_dir, 'newsdata_cache.json')

    def load_cache(self) -> Dict:
        """加载上次搜索的缓存"""
        if not os.path.exists(self.cache_file):
            return {
                "version": "v1.0",
                "last_search_time": None,
                "last_search_date": None,
                "fingerprint": {},
                "search_history": []
            }

        try:
            with open(self.cache_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            print(f"  [警告] 加载缓存失败: {e}")
            return {
                "version": "v1.0",
                "last_search_time": None,
                "last_search_date": None,
                "fingerprint": {},
                "search_history": []
            }

    def save_cache(self, fingerprint: Dict, articles: List[Dict]):
        """保存当前搜索的缓存"""
        now = datetime.now()
        cache_data = {
            "version": "v1.0",
            "last_search_time": now.strftime('%Y-%m-%d %H:%M:%S'),
            "last_search_date": now.strftime('%Y-%m-%d'),
            "fingerprint": fingerprint,
            "article_count": len(articles),
            "articles_sample": [
                {
                    "title": a.get('title', '')[:100],
                    "link": a.get('link', '')[:100],
                    "pubDate": a.get('pubDate', '')
                }
                for a in articles[:5]
            ]
        }

        # 保存历史记录（最近10次）
        old_cache = self.load_cache()
        if 'search_history' in old_cache:
            cache_data['search_history'] = old_cache['search_history'][-9:]  # 保留最近9次
        cache_data['search_history'].append({
            "time": now.strftime('%Y-%m-%d %H:%M:%S'),
            "article_count": len(articles),
            "fingerprint": fingerprint
        })

        try:
            with open(self.cache_file, 'w', encoding='utf-8') as f:
                json.dump(cache_data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"  [警告] 保存缓存失败: {e}")

    def compare_with_cache(self, current_fingerprint: Dict) -> tuple[bool, str]:
        """
        比较当前指纹与缓存指纹

        返回: (is_same, message)
        """
        cache = self.load_cache()

        # 如果没有缓存，说明是第一次搜索
        if not cache.get('fingerprint'):
            return False, "首次搜索，无历史记录"

        old_fingerprint = cache.get('fingerprint', {})

        # 比较指纹
        if current_fingerprint == old_fingerprint:
            last_search = cache.get('last_search_time', '未知')
            return True, f"与上次搜索（{last_search}）结果完全相同"

        # 计算相似度
        current_articles = set(current_fingerprint.keys())
        old_articles = set(old_fingerprint.keys())

        same_count = len(current_articles & old_articles)
        total_old = len(old_articles) if old_articles else 1

        similarity = same_count / total_old * 100 if total_old > 0 else 0

        if similarity >= 90:
            return False, f"相似度{similarity:.1f}%，有少量新内容"
        else:
            return False, f"相似度{similarity:.1f}%，内容有明显变化"

    def get_days_since_last_search(self) -> int:
        """获取距离上次搜索的天数"""
        cache = self.load_cache()
        last_date = cache.get('last_search_date')
        if not last_date:
            return 999  # 很久以前

        try:
            last_dt = datetime.strptime(last_date, '%Y-%m-%d')
            today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
            last_dt_midnight = last_dt.replace(hour=0, minute=0, second=0, microsecond=0)
            return (today - last_dt_midnight).days
        except:
            return 999


# ==================== 分类逻辑（复用v7版本） ====================

def contains_low_altitude_indicator(text):
    """检查是否包含低空经济相关内容"""
    text_lower = text.lower()
    indicators = [
        '低空经济', '低空飞行', '低空空域', '低空开放', '低空产业',
        'eVTOL', '飞行汽车', '城市空中交通', 'UAM', '通用航空', '通航',
        '低空旅游', '低空物流', '低空载客', '空中出租车', '无人机配送'
    ]
    return any(ind in text_lower for ind in indicators)


def contains_urban_renewal_indicator(text):
    """检查是否包含城市更新相关内容"""
    text_lower = text.lower()
    indicators = [
        '城市更新', '老旧小区改造', '城中村改造', '旧城改造',
        '存量改造', '城市有机更新', '城市更新项目', '城市更新基金'
    ]
    return any(ind in text_lower for ind in indicators)


def classify_article(article: Dict) -> str:
    """改进的分类逻辑（复用v7）"""
    title = article.get('title', '')
    summary = article.get('summary', '')

    # 检查搜索时记录的关键词
    search_keywords = article.get('keywords', [])
    for kw in search_keywords:
        if kw in KEYWORDS_LOW_ALTITUDE:
            if contains_low_altitude_indicator(title + ' ' + (summary or '')):
                return '低空经济'
        if kw in KEYWORDS_URBAN_RENEWAL:
            if contains_urban_renewal_indicator(title + ' ' + (summary or '')):
                return '城市更新'

    # 检查标题和摘要
    text = (title + ' ' + (summary or '')).lower()

    # 低空经济判断
    core_low_alt = ['低空经济', '低空飞行', '低空空域', '低空开放', '低空产业']
    if any(kw in text for kw in core_low_alt):
        return '低空经济'

    secondary_low_alt = ['无人机', 'eVTOL', '飞行汽车', '通用航空', '通航',
                       '城市空中交通', 'UAM', '低空旅游', '低空物流']
    matches_title = sum(1 for kw in secondary_low_alt if kw.lower() in title.lower())
    if matches_title >= 1:
        return '低空经济'

    matches_summary = sum(1 for kw in secondary_low_alt if kw.lower() in (summary or '').lower())
    if matches_summary >= 2:
        return '低空经济'

    # 城市更新判断
    core_urban = ['城市更新', '老旧小区改造', '城中村改造', '城市更新规划', '城市更新基金']
    if any(kw in text for kw in core_urban):
        return '城市更新'

    return '其他'


def calculate_article_score(article: Dict, topic: str) -> Dict:
    """计算文章评分（复用v7版本）"""
    score = 0
    details = []

    # 时间权重 (40分)
    publish_time = article.get('publish_time')
    if publish_time:
        try:
            date_str = publish_time[:19]
            pub_dt = None
            for fmt in ('%Y-%m-%dT%H:%M:%S', '%Y-%m-%d %H:%M:%S', '%Y-%m-%d'):
                try:
                    pub_dt = datetime.strptime(date_str, fmt)
                    break
                except:
                    continue
            if not pub_dt:
                pub_dt = datetime.strptime(date_str[:10], '%Y-%m-%d')

            days_old = (datetime.now() - pub_dt).days

            if days_old <= 1:
                time_score = 40
                details.append("时间:40 (1天内)")
            elif days_old <= 3:
                time_score = 35
                details.append("时间:35 (3天内)")
            elif days_old <= 7:
                time_score = 30
                details.append("时间:30 (7天内)")
            elif days_old <= 14:
                time_score = 20
                details.append(f"时间:20 ({days_old}天前)")
            else:
                time_score = 10
                details.append(f"时间:10 ({days_old}天前)")

            score += time_score
        except Exception as e:
            score += 10
            details.append(f"时间:10 (解析失败)")
    else:
        score += 5
        details.append("时间:5 (未知)")

    # 权威度 (35分)
    source = article.get('source', '').lower()
    if 'gov' in source or '政府' in source:
        auth_score = 35
        details.append("权威度:35 (政府)")
    elif '民航' in source or '工信部' in source:
        auth_score = 33
        details.append("权威度:33 (部委)")
    elif '新华网' in source or '人民网' in source or '央视' in source:
        auth_score = 30
        details.append("权威度:30 (官媒)")
    else:
        auth_score = 25
        details.append("权威度:25 (新闻API)")

    score += auth_score

    # 相关性 (25分)
    title = article.get('title', '')
    summary = article.get('summary', '')
    search_keywords = article.get('keywords', [])
    content = (title + ' ' + (summary or '')).lower()

    if topic == '低空经济':
        core_keywords = ['低空经济', '低空飞行', '低空空域', '低空开放', '低空产业']
        secondary_keywords = ['无人机', 'uav', 'evtol', '飞行汽车', '通用航空', '通航',
                           '城市空中交通', 'uam', '低空旅游', '低空物流']

        # 搜索关键词匹配
        if any(kw.lower() in [sk.lower() for sk in search_keywords] for kw in core_keywords):
            relevance = 25
            details.append("相关性:25 (搜索关键词核心匹配)")
        elif any(kw.lower() in [sk.lower() for sk in search_keywords] for kw in secondary_keywords):
            relevance = 20
            details.append("相关性:20 (搜索关键词次要匹配)")
        else:
            # 内容关键词匹配
            matches = sum(1 for kw in core_keywords if kw in content)
            if matches >= 1:
                relevance = 22
                details.append(f"相关性:22 (核心关键词{matches}个)")
            else:
                matches = sum(1 for kw in secondary_keywords if kw.lower() in content)
                if matches >= 2:
                    relevance = 18
                    details.append(f"相关性:18 (次要关键词{matches}个)")
                elif matches >= 1:
                    relevance = 15
                    details.append(f"相关性:15 (次要关键词{matches}个)")
                else:
                    relevance = 5
                    details.append("相关性:5 (无明确匹配)")

    elif topic == '城市更新':
        core_keywords = ['城市更新', '老旧小区改造', '城中村改造', '城市更新规划', '城市更新基金']
        secondary_keywords = ['城市改造', '旧城改造', '城市升级', '城市设计', '片区开发', '存量资产']

        if any(kw.lower() in [sk.lower() for sk in search_keywords] for kw in core_keywords):
            relevance = 25
            details.append("相关性:25 (搜索关键词核心匹配)")
        elif any(kw.lower() in [sk.lower() for sk in search_keywords] for kw in secondary_keywords):
            relevance = 20
            details.append("相关性:20 (搜索关键词次要匹配)")
        else:
            matches = sum(1 for kw in core_keywords if kw in content)
            if matches >= 1:
                relevance = 22
                details.append(f"相关性:22 (核心关键词{matches}个)")
            else:
                matches = sum(1 for kw in secondary_keywords if kw.lower() in content)
                if matches >= 2:
                    relevance = 18
                    details.append(f"相关性:18 (次要关键词{matches}个)")
                elif matches >= 1:
                    relevance = 15
                    details.append(f"相关性:15 (次要关键词{matches}个)")
                else:
                    relevance = 5
                    details.append("相关性:5 (无明确匹配)")
    else:
        relevance = 10
        details.append("相关性:10 (其他)")

    score += relevance

    article['score'] = score
    article['score_details'] = ' | '.join(details)
    article['topic'] = topic

    return article


# ==================== 数据收集 ====================

def generate_fingerprint(articles: List[Dict]) -> Dict:
    """
    生成搜索结果的指纹
    使用URL作为唯一标识，标题作为辅助验证
    """
    fingerprint = {}
    for article in articles:
        link = article.get('link', '')
        title = article.get('title', '')[:100]

        if link:
            # 生成链接的哈希作为key
            link_hash = hashlib.md5(link.encode('utf-8')).hexdigest()[:16]
            fingerprint[link_hash] = {
                'link': link[:100],
                'title': title
            }

    return fingerprint


class IntegratedDataCollectorV8:
    def __init__(self):
        self.cache_manager = SearchCache(CACHE_DIR)
        self.results = {
            "version": "v8.0 (自检重试版)",
            "collect_time": datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            "data_sources": [],
            "all_articles_count": 0,
            "raw_articles_count": 0,
            "final_results": {
                "低空经济": [],
                "城市更新": [],
                "其他": []
            },
            "stats": {
                "low_altitude": {"raw": 0, "filtered": 0},
                "urban_renewal": {"raw": 0, "filtered": 0}
            },
            "retry_info": {
                "enabled": ENABLE_RETRY,
                "max_retries": MAX_RETRIES,
                "retry_interval": RETRY_INTERVAL,
                "actual_retries": 0,
                "retry_history": []
            }
        }

    def collect_newsdata_io_with_retry(self, keywords, limit_per_keyword=10) -> List[Dict]:
        """
        从NewsData.io收集新闻（带重试机制）
        """
        print(f"\n[数据源] NewsData.io (启用自检重试)")
        articles = []

        if not NEWSDATA_API_KEY:
            print("[跳过] NewsData.io - 未配置API Key")
            return articles

        retry_count = 0
        retry_history = []

        while retry_count <= MAX_RETRIES:
            retry_count += 1
            attempt_articles = []
            current_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

            print(f"\n  {'='*60}")
            print(f"  第 {retry_count} 次尝试 - {current_time}")
            print(f"  {'='*60}")

            try:
                # 收集数据
                for keyword in keywords[:4]:
                    url = "https://newsdata.io/api/1/news"
                    params = {
                        "apikey": NEWSDATA_API_KEY,
                        "q": keyword,
                        "language": "zh",
                        "size": limit_per_keyword
                    }

                    print(f"    正在搜索: {keyword} (最多{limit_per_keyword}篇)")
                    response = requests.get(url, params=params, timeout=10)

                    if response.status_code == 200:
                        data = response.json()
                        if data.get('status') == 'success':
                            results = data.get('results', [])
                            print(f"    [成功] 找到 {len(results)} 篇文章")

                            for item in results:
                                article = {
                                    "title": item.get('title', ''),
                                    "summary": item.get('description', ''),
                                    "publish_time": item.get('pubDate'),
                                    "source": item.get('source_id', 'NewsData'),
                                    "link": item.get('link'),
                                    "keywords": [keyword],
                                    "data_source_type": "newsdata_io"
                                }
                                attempt_articles.append(article)
                        else:
                            print(f"    [API错误] {data.get('message', '未知错误')}")
                    else:
                        print(f"    [HTTP错误] {response.status_code}")

                    time.sleep(0.5)  # 避免过快请求

                # 去重
                unique_articles = []
                seen_links = set()
                for article in attempt_articles:
                    link = article.get('link', '')
                    if link and link not in seen_links:
                        seen_links.add(link)
                        unique_articles.append(article)

                print(f"\n  [去重] 原始文章数: {len(attempt_articles)}")
                print(f"  [去重] 去重后: {len(unique_articles)}")

                # 生成指纹
                fingerprint = generate_fingerprint(unique_articles)

                # 自检：与上次结果比较
                is_same, message = self.cache_manager.compare_with_cache(fingerprint)
                print(f"\n  [自检] {message}")

                if is_same:
                    # 结果相同，需要重试
                    if retry_count <= MAX_RETRIES and ENABLE_RETRY:
                        wait_minutes = RETRY_INTERVAL // 60
                        print(f"\n  ⚠️  搜索结果未更新，等待 {wait_minutes} 分钟后重试...")
                        print(f"  当前进度: {retry_count}/{MAX_RETRIES}")

                        retry_history.append({
                            "attempt": retry_count,
                            "time": current_time,
                            "result": "same_as_previous",
                            "message": message,
                            "article_count": len(unique_articles)
                        })

                        # 等待
                        if retry_count < MAX_RETRIES:
                            print(f"  [等待] 预计重试时间: {(datetime.now() + timedelta(seconds=RETRY_INTERVAL)).strftime('%H:%M:%S')}")
                            time.sleep(RETRY_INTERVAL)
                        else:
                            print(f"\n  [停止] 已达到最大重试次数 ({MAX_RETRIES})，使用当前结果")

                        # 继续下一次循环
                        continue
                    else:
                        # 不重试或达到上限，使用当前结果
                        print(f"  [使用] 使用当前收集的 {len(unique_articles)} 篇文章")
                        articles = unique_articles
                        break
                else:
                    # 结果不同，直接使用
                    print(f"  [使用] 使用最新收集的 {len(unique_articles)} 篇文章")

                    retry_history.append({
                        "attempt": retry_count,
                        "time": current_time,
                        "result": "new_content",
                        "message": message,
                        "article_count": len(unique_articles)
                    })

                    articles = unique_articles
                    break

            except Exception as e:
                print(f"\n  [错误] 数据收集失败: {str(e)}")

                retry_history.append({
                    "attempt": retry_count,
                    "time": current_time,
                    "result": "error",
                    "message": str(e),
                    "article_count": 0
                })

                if retry_count < MAX_RETRIES:
                    print(f"  [重试] 等待 60 秒后重试...")
                    time.sleep(60)
                else:
                    print(f"  [停止] 已达到最大重试次数")
                    break

        # 更新重试信息
        self.results['retry_info']['actual_retries'] = retry_count
        self.results['retry_info']['retry_history'] = retry_history

        if articles:
            # 保存缓存
            fingerprint = generate_fingerprint(articles)
            self.cache_manager.save_cache(fingerprint, articles)
            self.results['data_sources'].append(f"NewsData.io (重试{retry_count}次)")

        return articles

    def collect_all(self):
        """收集所有数据源"""
        print("=" * 70)
        print("整合数据源收集 v8.0 (自检重试版)")
        print(f"⏰ 开始时间: {self.results['collect_time']}")
        print(f"🔄 重试机制: {'启用' if ENABLE_RETRY else '禁用'}")
        print(f"🔄 最大重试: {MAX_RETRIES} 次")
        print(f"🔄 重试间隔: {RETRY_INTERVAL//60} 分钟")
        print("=" * 70)

        # 收集NewsData.io数据（带重试）
        all_articles = self.collect_newsdata_io_with_retry(KEYWORDS_LOW_ALTITUDE + KEYWORDS_URBAN_RENEWAL, limit_per_keyword=10)

        self.results['raw_articles_count'] = len(all_articles)

        # 去重（标题和链接）
        seen = set()
        deduped_articles = []
        for article in all_articles:
            title = article.get('title', '')
            link = article.get('link', '')

            # 生成唯一标识
            if link:
                key = link
            elif title:
                key = title[:100]
            else:
                continue

            if key not in seen:
                seen.add(key)
                deduped_articles.append(article)

        print(f"\n[去重] 去重前: {len(all_articles)} 篇")
        print(f"[去重] 去重后: {len(deduped_articles)} 篇")

        # 分类和评分
        print(f"\n[分类] 开始分类...")

        for article in deduped_articles:
            try:
                topic = classify_article(article)

                if topic == '低空经济':
                    self.results['stats']['low_altitude']['raw'] += 1
                elif topic == '城市更新':
                    self.results['stats']['urban_renewal']['raw'] += 1

                # 评分
                scored_article = calculate_article_score(article, topic)

                # 根据主题过滤
                if topic in ['低空经济', '城市更新']:
                    if scored_article['score'] >= 40:  # 最低40分才保留
                        self.results['final_results'][topic].append(scored_article)
                        if topic == '低空经济':
                            self.results['stats']['low_altitude']['filtered'] += 1
                        elif topic == '城市更新':
                            self.results['stats']['urban_renewal']['filtered'] += 1
                else:
                    self.results['final_results']['其他'].append(scored_article)

            except Exception as e:
                print(f"  [警告] 处理文章失败: {str(e)}")
                continue

        # 统计总数
        self.results['all_articles_count'] = (
            len(self.results['final_results']['低空经济']) +
            len(self.results['final_results']['城市更新']) +
            len(self.results['final_results']['其他'])
        )

        # 显示统计
        print(f"\n[统计] 分类完成:")
        print(f"  低空经济: {self.results['stats']['low_altitude']['raw']} 篇 -> {self.results['stats']['low_altitude']['filtered']} 篇 (≥40分)")
        print(f"  城市更新: {self.results['stats']['urban_renewal']['raw']} 篇 -> {self.results['stats']['urban_renewal']['filtered']} 篇 (≥40分)")
        print(f"  其他: {len(self.results['final_results']['其他'])} 篇")
        print(f"  总计: {self.results['all_articles_count']} 篇")

        # 显示重试统计
        retry_info = self.results['retry_info']
        print(f"\n[重试] 统计:")
        print(f"  实际重试次数: {retry_info['actual_retries']}")
        print(f"  重试历史:")
        for h in retry_info['retry_history']:
            print(f"    {h['attempt']}. {h['time']} - {h['result']} - {h['article_count']} 篇")

        # 保存结果
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        output_file = os.path.join(DATA_DIR, f'enhanced_v8_{timestamp}.json')

        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(self.results, f, ensure_ascii=False, indent=2)

        print(f"\n✅ 数据已保存: enhanced_v8_{timestamp}.json")
        print(f"📊 缓存文件: {os.path.join(CACHE_DIR, 'newsdata_cache.json')}")

        return self.results


if __name__ == "__main__":
    collector = IntegratedDataCollectorV8()
    results = collector.collect_all()
