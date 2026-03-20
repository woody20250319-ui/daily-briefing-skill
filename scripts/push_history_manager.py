#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
推送历史记录管理模块
记录已推送的文章，避免重复推送
"""

import json
import os
from datetime import datetime
from typing import List, Set, Dict

class PushHistoryManager:
    def __init__(self, history_file=None):
        """初始化推送历史管理器"""
        if history_file is None:
            # 默认历史文件路径
            script_dir = os.path.dirname(os.path.abspath(__file__))
            data_dir = os.path.join(os.path.dirname(script_dir), 'data')
            history_file = os.path.join(data_dir, 'push_history.json')

        self.history_file = history_file
        self.history = self._load_history()

    def _load_history(self) -> Dict:
        """加载推送历史"""
        if not os.path.exists(self.history_file):
            return {
                "version": "v1.0",
                "created_at": datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                "last_updated": datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                "pushed_articles": [],  # 已推送文章列表
                "stats": {
                    "total_pushed": 0,
                    "by_date": {}
                }
            }

        try:
            with open(self.history_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            print(f"[警告] 加载推送历史失败: {e}")
            return {
                "version": "v1.0",
                "created_at": datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                "last_updated": datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                "pushed_articles": [],
                "stats": {"total_pushed": 0, "by_date": {}}
            }

    def _save_history(self):
        """保存推送历史"""
        self.history["last_updated"] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        try:
            os.makedirs(os.path.dirname(self.history_file), exist_ok=True)
            with open(self.history_file, 'w', encoding='utf-8') as f:
                json.dump(self.history, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"[警告] 保存推送历史失败: {e}")

    def _generate_article_key(self, article: Dict) -> str:
        """生成文章的唯一标识"""
        # 优先使用链接
        link = article.get('link', '').strip()
        if link:
            # 简化URL，移除查询参数
            link_clean = link.split('?')[0].split('#')[0]
            return f"link:{link_clean}"

        # 次选使用标题 + 来源
        title = article.get('title', '').strip()
        source = article.get('source', '').strip()
        if title:
            # 标准化标题：移除空格和特殊字符
            title_clean = ''.join(c for c in title if c.isalnum()).lower()
            return f"title:{title_clean}|source:{source}"

        # 最后使用ID（如果存在）
        article_id = article.get('id', '')
        if article_id:
            return f"id:{article_id}"

        return f"unknown:{datetime.now().timestamp()}"

    def is_pushed(self, article: Dict) -> bool:
        """检查文章是否已推送过"""
        article_key = self._generate_article_key(article)

        for pushed in self.history['pushed_articles']:
            if pushed.get('article_key') == article_key:
                return True

        return False

    def add_pushed_article(self, article: Dict, topic: str, score: float = 0):
        """添加已推送文章到历史记录"""
        article_key = self._generate_article_key(article)

        # 检查是否已存在
        for pushed in self.history['pushed_articles']:
            if pushed.get('article_key') == article_key:
                # 更新推送时间
                pushed['last_pushed_at'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                pushed['push_count'] = pushed.get('push_count', 0) + 1
                self._save_history()
                return

        # 添加新记录
        today = datetime.now().strftime('%Y-%m-%d')
        record = {
            "article_key": article_key,
            "title": article.get('title', '')[:100],
            "link": article.get('link', ''),
            "source": article.get('source', ''),
            "topic": topic,
            "score": score,
            "first_pushed_at": datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            "last_pushed_at": datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            "push_count": 1
        }

        self.history['pushed_articles'].append(record)
        self.history['stats']['total_pushed'] += 1

        # 按日期统计
        if today not in self.history['stats']['by_date']:
            self.history['stats']['by_date'][today] = 0
        self.history['stats']['by_date'][today] += 1

        # 保存
        self._save_history()

    def filter_pushed(self, articles: List[Dict]) -> List[Dict]:
        """过滤掉已推送的文章"""
        filtered = []
        for article in articles:
            if not self.is_pushed(article):
                filtered.append(article)
            else:
                print(f"  [跳过] 已推送过: {article.get('title', '')[:50]}...")

        return filtered

    def cleanup_old_records(self, days=30):
        """清理旧记录（保留最近N天的记录）"""
        cutoff_date = datetime.now() - datetime.timedelta(days=days)
        cutoff_str = cutoff_date.strftime('%Y-%m-%d')

        original_count = len(self.history['pushed_articles'])
        self.history['pushed_articles'] = [
            record for record in self.history['pushed_articles']
            if record.get('first_pushed_at', '').split()[0] >= cutoff_str
        ]

        removed = original_count - len(self.history['pushed_articles'])
        if removed > 0:
            print(f"[清理] 移除了 {removed} 条超过 {days} 天的历史记录")
            self._save_history()

    def get_stats(self) -> Dict:
        """获取统计信息"""
        return self.history.get('stats', {})

    def get_recent_pushed(self, limit=10) -> List[Dict]:
        """获取最近推送的文章"""
        recent = sorted(
            self.history['pushed_articles'],
            key=lambda x: x.get('last_pushed_at', ''),
            reverse=True
        )
        return recent[:limit]


if __name__ == "__main__":
    # 测试代码
    print("=" * 70)
    print("推送历史管理器 - 测试")
    print("=" * 70)

    manager = PushHistoryManager()

    # 测试文章
    test_article1 = {
        'title': '测试文章1：低空经济发展规划发布',
        'link': 'https://example.com/article1',
        'source': '政府网',
    }

    test_article2 = {
        'title': '测试文章2：城市更新政策解读',
        'link': 'https://example.com/article2',
        'source': '媒体',
    }

    # 检查是否推送过
    print(f"\n[检查] 文章1是否已推送: {manager.is_pushed(test_article1)}")
    print(f"[检查] 文章2是否已推送: {manager.is_pushed(test_article2)}")

    # 添加推送记录
    print(f"\n[添加] 添加文章1到推送历史")
    manager.add_pushed_article(test_article1, '低空经济', 75.5)

    print(f"[检查] 文章1是否已推送: {manager.is_pushed(test_article1)}")

    # 添加第二条
    manager.add_pushed_article(test_article2, '城市更新', 68.0)

    # 过滤测试
    articles_to_filter = [test_article1, test_article2]
    filtered = manager.filter_pushed(articles_to_filter)
    print(f"\n[过滤] {len(articles_to_filter)} 篇文章 -> {len(filtered)} 篇（已过滤）")

    # 获取统计
    stats = manager.get_stats()
    print(f"\n[统计] 总推送数: {stats.get('total_pushed', 0)}")
    print(f"[统计] 按日期: {stats.get('by_date', {})}")

    # 获取最近推送
    recent = manager.get_recent_pushed(3)
    print(f"\n[最近推送]")
    for i, record in enumerate(recent, 1):
        print(f"  {i}. {record.get('title', '')}")

    print("\n" + "=" * 70)
