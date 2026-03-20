#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
政府网站爬虫 v2.0 - 增强版
爬取8个权威政府部门：国务院、发改委、住建部、自然资源部、民航局、工信部、交通部、统计局
"""

import requests
from bs4 import BeautifulSoup
from datetime import datetime, timedelta
import os
import sys
import re
import time
from typing import List, Dict, Optional
from random import choice, uniform
import json
import hashlib

# 设置输出编码
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

# ==================== 配置区域 ====================

# 主题配置
TOPICS = {
    "低空经济": {
        "keywords": [
            "低空经济", "低空空域", "通用航空", "无人机产业",
            "eVTOL", "电动垂直起降", "城市空中交通", "UAM",
            "低空飞行", "飞行汽车", "低空开放", "空域改革",
            "无人机物流", "低空旅游", "无人机配送", "低空产业",
            "通用机场", "飞行器", "无人驾驶", "空中交通"
        ],
    },
    "城市更新": {
        "keywords": [
            "城市更新", "城市更新改造", "老旧小区改造", "城中村改造",
            "旧城改造", "城市有机更新", "存量盘活", "城市更新基金",
            "城市设计", "旧改", "棚改", "老旧小区", "城中村",
            "城市升级", "城市复兴", "存量改造", "资产盘活"
        ],
    }
}

# 时间范围：近30天
TIME_RANGE_DAYS = 30

# 每个主题输出数量
MAX_ARTICLES_PER_TOPIC = 10

# 请求头配置
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
    'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
    'Accept-Encoding': 'gzip, deflate, br',
    'Connection': 'keep-alive',
    'Upgrade-Insecure-Requests': '1',
}

# ==================== 政府网站配置 ====================

GOV_SITES = {
    "国务院": {
        "name": "国务院",
        "base_url": "https://www.gov.cn",
        "news_url": "https://www.gov.cn/xinwen/",
        "policy_url": "https://www.gov.cn/zhengce/",
        "selectors": {
            "news_list": ".news_box .news_list li",
            "news_title": "a",
            "news_link": "a",
            "news_date": ".date",
            "policy_list": ".policy_list li",
            "policy_title": "a",
            "policy_link": "a",
            "policy_date": ".date"
        }
    },
    "发改委": {
        "name": "国家发展和改革委员会",
        "base_url": "https://www.ndrc.gov.cn",
        "news_url": "https://www.ndrc.gov.cn/xxgk/jd/",
        "policy_url": "https://www.ndrc.gov.cn/xxgk/zcfb/",
        "selectors": {
            "news_list": ".list li",
            "news_title": "a",
            "news_link": "a",
            "news_date": ".time",
        }
    },
    "住建部": {
        "name": "住房和城乡建设部",
        "base_url": "https://www.mohurd.gov.cn",
        "news_url": "https://www.mohurd.gov.cn/xinwen/",
        "policy_url": "https://www.mohurd.gov.cn/zcfg/",
        "selectors": {
            "news_list": ".news-list li",
            "news_title": "a",
            "news_link": "a",
            "news_date": ".date",
        }
    },
    "自然资源部": {
        "name": "自然资源部",
        "base_url": "https://www.mnr.gov.cn",
        "news_url": "https://www.mnr.gov.cn/xwdt/",
        "policy_url": "https://www.mnr.gov.cn/zcwj/",
        "selectors": {
            "news_list": ".news-list li",
            "news_title": "a",
            "news_link": "a",
            "news_date": ".date",
        }
    },
    "民航局": {
        "name": "中国民用航空局",
        "base_url": "https://www.caac.gov.cn",
        "news_url": "https://www.caac.gov.cn/XWZX/XWZXHYTZX/",
        "policy_url": "https://www.caac.gov.cn/XXGK/XXGKZCFB/",
        "selectors": {
            "news_list": ".list li",
            "news_title": "a",
            "news_link": "a",
            "news_date": ".time",
        }
    },
    "工信部": {
        "name": "工业和信息化部",
        "base_url": "https://www.miit.gov.cn",
        "news_url": "https://www.miit.gov.cn/xwdt/",
        "policy_url": "https://www.miit.gov.cn/jgsj/",
        "selectors": {
            "news_list": ".list li",
            "news_title": "a",
            "news_link": "a",
            "news_date": ".time",
        }
    },
    "交通部": {
        "name": "交通运输部",
        "base_url": "https://www.mot.gov.cn",
        "news_url": "https://www.mot.gov.cn/xinxijiaoliu/",
        "policy_url": "https://www.mot.gov.cn/zhengcejiedu/",
        "selectors": {
            "news_list": ".list li",
            "news_title": "a",
            "news_link": "a",
            "news_date": ".date",
        }
    },
    "统计局": {
        "name": "国家统计局",
        "base_url": "https://www.stats.gov.cn",
        "news_url": "https://www.stats.gov.cn/sj/",
        "data_url": "https://www.stats.gov.cn/tjsj/",
        "selectors": {
            "news_list": ".list li",
            "news_title": "a",
            "news_link": "a",
            "news_date": ".time",
        }
    }
}

# ==================== 工具函数 ====================

def get_random_delay():
    """获取随机延迟"""
    return uniform(1, 3)

def normalize_url(url, base_url):
    """标准化URL"""
    if url.startswith('http'):
        return url
    elif url.startswith('/'):
        return base_url + url
    else:
        return base_url + '/' + url

def extract_date(date_str):
    """提取日期"""
    if not date_str:
        return None

    # 尝试多种日期格式
    date_patterns = [
        r'(\d{4})-(\d{1,2})-(\d{1,2})',  # 2024-03-01
        r'(\d{4})年(\d{1,2})月(\d{1,2})日',  # 2024年3月1日
        r'(\d{4})\.(\d{1,2})\.(\d{1,2})',  # 2024.03.01
    ]

    for pattern in date_patterns:
        match = re.search(pattern, date_str)
        if match:
            year, month, day = match.groups()
            try:
                return datetime(int(year), int(month), int(day))
            except:
                continue

    return None

def is_relevant(title, content, keywords):
    """判断文章是否相关"""
    if not title and not content:
        return False

    text = (title or '') + ' ' + (content or '')

    # 检查是否包含任意关键词
    for keyword in keywords:
        if keyword in text:
            return True

    return False

def calculate_relevance_score(title, content, keywords):
    """计算相关性得分"""
    if not title and not content:
        return 0

    text = (title or '') + ' ' + (content or '')
    text = text.lower()

    score = 0
    for keyword in keywords:
        keyword_lower = keyword.lower()
        # 标题中的关键词权重更高
        if keyword_lower in (title or '').lower():
            score += 10
        # 正文中的关键词
        count = text.count(keyword_lower)
        score += count * 2

    return score

# ==================== 爬虫类 ====================

class GovernmentCrawler:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update(HEADERS)
        self.articles = []

    def crawl_site(self, site_name):
        """爬取单个政府网站"""
        print(f"\n[开始] 爬取 {site_name}")

        site_config = GOV_SITES.get(site_name)
        if not site_config:
            print(f"  [错误] 未找到 {site_name} 的配置")
            return []

        articles = []

        # 爬取新闻
        if 'news_url' in site_config:
            print(f"  [步骤1/2] 爬取新闻...")
            news_articles = self.crawl_news(site_config)
            articles.extend(news_articles)

        # 爬取政策
        if 'policy_url' in site_config:
            print(f"  [步骤2/2] 爬取政策...")
            policy_articles = self.crawl_policy(site_config)
            articles.extend(policy_articles)

        print(f"  [完成] {site_name}: 获取到 {len(articles)} 篇文章")
        return articles

    def crawl_news(self, site_config):
        """爬取新闻"""
        articles = []
        url = site_config['news_url']
        selectors = site_config.get('selectors', {})

        try:
            response = self.session.get(url, timeout=10)
            response.encoding = 'utf-8'

            soup = BeautifulSoup(response.text, 'html.parser')

            # 尝试不同的选择器
            news_items = None
            possible_selectors = [
                selectors.get('news_list'),
                'ul li',
                '.news-list li',
                '.list li',
                'article',
                '.news-box li'
            ]

            for selector in possible_selectors:
                if selector:
                    items = soup.select(selector)
                    if items:
                        news_items = items[:20]  # 最多20篇
                        break

            if not news_items:
                print(f"    [警告] 未找到新闻列表")
                return articles

            for item in news_items:
                article = self.extract_article(item, site_config, 'news')
                if article and self.is_valid_article(article):
                    articles.append(article)

            time.sleep(get_random_delay())

        except Exception as e:
            print(f"    [错误] {str(e)}")

        return articles

    def crawl_policy(self, site_config):
        """爬取政策文件"""
        articles = []
        url = site_config['policy_url']
        selectors = site_config.get('selectors', {})

        try:
            response = self.session.get(url, timeout=10)
            response.encoding = 'utf-8'

            soup = BeautifulSoup(response.text, 'html.parser')

            # 尝试不同的选择器
            policy_items = None
            possible_selectors = [
                selectors.get('policy_list'),
                selectors.get('news_list'),
                'ul li',
                '.policy-list li',
                '.list li'
            ]

            for selector in possible_selectors:
                if selector:
                    items = soup.select(selector)
                    if items:
                        policy_items = items[:20]
                        break

            if not policy_items:
                print(f"    [警告] 未找到政策列表")
                return articles

            for item in policy_items:
                article = self.extract_article(item, site_config, 'policy')
                if article and self.is_valid_article(article):
                    articles.append(article)

            time.sleep(get_random_delay())

        except Exception as e:
            print(f"    [错误] {str(e)}")

        return articles

    def extract_article(self, item, site_config, article_type):
        """从HTML元素中提取文章信息"""
        try:
            # 提取标题和链接
            title_elem = item.select_one('a')
            if not title_elem:
                return None

            title = title_elem.get_text(strip=True)
            link = title_elem.get('href', '')

            # 标准化链接
            link = normalize_url(link, site_config['base_url'])

            # 提取日期
            date_elem = item.select_one('.date, .time, .pub-time')
            if date_elem:
                date_text = date_elem.get_text(strip=True)
                publish_date = extract_date(date_text)
            else:
                publish_date = None

            # 提取摘要（如果有的话）
            summary_elem = item.select_one('.summary, .desc')
            summary = summary_elem.get_text(strip=True) if summary_elem else ''

            # 生成唯一ID
            article_id = hashlib.md5(link.encode()).hexdigest()[:16]

            return {
                'id': article_id,
                'title': title,
                'summary': summary,
                'link': link,
                'publish_date': publish_date,
                'source': site_config['name'],
                'type': article_type,
                'data_source_type': 'government'
            }

        except Exception as e:
            print(f"    [提取错误] {str(e)}")
            return None

    def is_valid_article(self, article):
        """判断文章是否有效"""
        # 必须有标题
        if not article.get('title'):
            return False

        # 必须有链接
        if not article.get('link'):
            return False

        # 检查日期是否在时间范围内
        publish_date = article.get('publish_date')
        if publish_date:
            days_old = (datetime.now() - publish_date).days
            if days_old > TIME_RANGE_DAYS:
                return False

        return True

    def filter_by_topic(self, articles, topic_name):
        """按主题过滤文章"""
        topic_config = TOPICS.get(topic_name, {})
        keywords = topic_config.get('keywords', [])

        filtered_articles = []

        for article in articles:
            title = article.get('title', '')
            summary = article.get('summary', '')

            if is_relevant(title, summary, keywords):
                # 计算相关性得分
                relevance_score = calculate_relevance_score(title, summary, keywords)

                # 添加得分
                article['relevance_score'] = relevance_score
                article['topic'] = topic_name

                filtered_articles.append(article)

        # 按相关性得分排序
        filtered_articles.sort(key=lambda x: x.get('relevance_score', 0), reverse=True)

        # 取前N篇
        return filtered_articles[:MAX_ARTICLES_PER_TOPIC]

    def crawl_all_sites(self):
        """爬取所有政府网站"""
        print("=" * 70)
        print("政府网站爬虫 v2.0")
        print(f"⏰ 开始时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print("=" * 70)

        all_articles = []

        # 按优先级爬取
        priority_order = [
            "国务院", "发改委", "住建部", "自然资源部",
            "民航局", "工信部", "交通部", "统计局"
        ]

        for site_name in priority_order:
            try:
                articles = self.crawl_site(site_name)
                all_articles.extend(articles)
            except Exception as e:
                print(f"\n  [错误] 爬取 {site_name} 失败: {str(e)}")

        # 过滤文章
        print("\n" + "=" * 70)
        print("过滤文章...")
        print("=" * 70)

        low_altitude_articles = self.filter_by_topic(all_articles, "低空经济")
        urban_articles = self.filter_by_topic(all_articles, "城市更新")

        # 构建结果
        result = {
            "version": "v2.0 (增强版政府爬虫）",
            "crawl_time": datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            "data_sources": [site['name'] for site in GOV_SITES.values()],
            "all_articles_count": len(all_articles),
            "final_results": {
                "低空经济": low_altitude_articles,
                "城市更新": urban_articles
            }
        }

        return result

# ==================== 主函数 ====================

def main():
    """主函数"""
    crawler = GovernmentCrawler()
    result = crawler.crawl_all_sites()

    # 保存结果
    data_dir = os.path.join(os.path.dirname(__file__), '..', 'data', 'gov_articles')
    os.makedirs(data_dir, exist_ok=True)

    result_file = os.path.join(data_dir, f"gov_articles_v2_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json")
    with open(result_file, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    print("\n" + "=" * 70)
    print("爬取完成")
    print(f"   总文章数: {result['all_articles_count']}")
    print(f"   低空经济: {len(result['final_results']['低空经济'])} 篇")
    print(f"   城市更新: {len(result['final_results']['城市更新'])} 篇")
    print(f"   保存位置: {result_file}")
    print("=" * 70)

    return result

if __name__ == "__main__":
    main()
