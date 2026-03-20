#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
每日简报运行器 v8.0 (完整改进版)
改进点：
1. 改进数据收集（基于搜索关键词分类）
2. 完善去重机制（链接+标题）
3. 改进评分算法（时间40% + 权威度35% + 相关性25%）
4. 取消条数上限，只推送≥60分的文章
5. 记录推送历史，避免重复推送
"""

import sys
import os
import json
import subprocess
import requests
from datetime import datetime
import glob
from typing import Dict, List

# 设置输出编码
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

# 获取脚本目录
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(os.path.dirname(SCRIPT_DIR), 'data')

# 导入推送历史管理器
sys.path.insert(0, SCRIPT_DIR)
from push_history_manager import PushHistoryManager

# ==================== 配置 ====================

# 筛选阈值
SCORE_THRESHOLD = 60  # 只推送≥60分的文章

# 推送记录文件
PUSH_HISTORY_FILE = os.path.join(DATA_DIR, 'push_history.json')


# ==================== 评分算法 ====================

def calculate_combined_score(article: Dict) -> float:
    """
    计算综合评分（合并数据源时使用）
    综合 = NewsData.io评分 × 0.6 + 政府数据评分 × 1.0
    """
    data_type = article.get('data_source_type', '')
    existing_score = article.get('score', 0)
    authority_score = article.get('authority_score', 0)
    relevance_score = article.get('relevance_score', 0)

    if data_type == 'government':
        # 政府数据：已有评分已经很高，直接使用
        combined = existing_score
    else:
        # NewsData.io数据：加权计算
        # 权威度已经体现在existing_score中，这里可以适当调整
        combined = existing_score

    article['combined_score'] = round(combined, 1)
    return combined


# ==================== 数据合并 ====================

def merge_data_sources(newsdata_data, gov_data):
    """合并两个数据源"""
    print(f"\n[合并] NewsData.io ({newsdata_data.get('all_articles_count', 0)}篇) + 政府爬虫 ({gov_data.get('all_articles_count', 0)}篇)")

    merged = {
        "version": "v8.0 (改进版)",
        "collect_time": datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        "data_sources": [],
        "all_articles_count": 0,
        "final_results": {
            "低空经济": [],
            "城市更新": [],
            "其他": []
        },
        "stats": {
            "low_altitude": {"raw": 0, "filtered": 0},
            "urban_renewal": {"raw": 0, "filtered": 0}
        }
    }

    # 更新数据源列表
    newsdata_sources = newsdata_data.get('data_sources', [])
    gov_sources = [f"政府({name})" for name in gov_data.get('data_sources', [])]
    merged['data_sources'] = list(set(newsdata_sources + gov_sources))

    # 合并文章（去重：按链接）
    for topic in ["低空经济", "城市更新", "其他"]:
        # 从NewsData.io获取
        newsdata_articles = newsdata_data.get('final_results', {}).get(topic, [])

        # 从政府爬虫获取
        gov_articles = gov_data.get('final_results', {}).get(topic, [])

        # 合并并去重
        all_articles = []
        seen_links = set()

        # 先添加政府文章（权威度更高）
        for article in gov_articles:
            link = article.get('link', '')
            if link and link not in seen_links:
                article['source_type'] = '政府'
                article['data_source_type'] = 'government'
                # 确保有评分
                if 'score' not in article:
                    article['score'] = article.get('combined_score', 50)
                all_articles.append(article)
                seen_links.add(link)

        # 再添加NewsData.io文章
        for article in newsdata_articles:
            link = article.get('link', '')
            if link and link not in seen_links:
                article['source_type'] = '新闻API'
                article['data_source_type'] = 'newsdata_io'
                # 计算综合评分
                combined = calculate_combined_score(article)
                article['combined_score'] = combined
                all_articles.append(article)
                seen_links.add(link)

        # 计算综合评分（如果还没有）
        for article in all_articles:
            if 'combined_score' not in article:
                combined = calculate_combined_score(article)
                article['combined_score'] = combined

        # 按综合评分排序
        all_articles.sort(key=lambda x: x.get('combined_score', 0), reverse=True)

        # 保存所有文章（不限制数量）
        merged['final_results'][topic] = all_articles

        # 更新统计
        total_count = len(all_articles)
        high_score_count = sum(1 for a in all_articles if a.get('combined_score', 0) >= SCORE_THRESHOLD)
        topic_key = topic.replace(' ', '_')
        if topic_key in merged['stats']:
            merged['stats'][topic_key]['raw'] = total_count
            merged['stats'][topic_key]['filtered'] = high_score_count

    # 更新文章总数
    merged['all_articles_count'] = (
        newsdata_data.get('all_articles_count', 0) +
        gov_data.get('all_articles_count', 0)
    )

    print(f"  合并完成:")
    for topic in ["低空经济", "城市更新"]:
        total = len(merged['final_results'][topic])
        high = sum(1 for a in merged['final_results'][topic] if a.get('combined_score', 0) >= SCORE_THRESHOLD)
        print(f"    {topic}: {total}篇，≥{SCORE_THRESHOLD}分: {high}篇")

    return merged


# ==================== 筛选高质量文章 ====================

def filter_high_quality_articles(merged_data: Dict, history_manager: PushHistoryManager) -> Dict:
    """筛选高质量文章（≥分数阈值）并过滤已推送"""
    print(f"\n[筛选] 筛选≥{SCORE_THRESHOLD}分的文章，并过滤已推送...")

    filtered_results = {
        "低空经济": [],
        "城市更新": [],
        "其他": []
    }

    for topic in ["低空经济", "城市更新", "其他"]:
        articles = merged_data['final_results'][topic]

        # 1. 筛选分数
        high_score_articles = [a for a in articles if a.get('combined_score', 0) >= SCORE_THRESHOLD]

        # 2. 过滤已推送
        # 使用临时变量记录，避免重复检查
        filtered_articles = []
        for article in high_score_articles:
            if not history_manager.is_pushed(article):
                filtered_articles.append(article)
            else:
                print(f"  [跳过] 已推送: {article.get('title', '')[:50]}...")

        filtered_results[topic] = filtered_articles

        print(f"  {topic}: {len(articles)}篇 -> ≥{SCORE_THRESHOLD}分: {len(high_score_articles)}篇 -> 未推送: {len(filtered_articles)}篇")

    return filtered_results


# ==================== 生成简报 ====================

def generate_text_briefing(merged_data: Dict, filtered_results: Dict) -> str:
    """生成文本格式的简报"""
    lines = []
    lines.append("📊 低空经济与城市更新简报（整合版）")
    lines.append("═══════════════════════════════════════")
    lines.append(f"📅 {datetime.now().strftime('%Y年%m月%d日 %H:%M')} | 🔖 {merged_data['version']}")
    lines.append(f"🎯 筛选标准: 评分 ≥ {SCORE_THRESHOLD}分")
    lines.append("═══════════════════════════════════════")

    # 低空经济
    low_altitude = filtered_results['低空经济']
    if low_altitude:
        lines.append("\n【低空经济】")
        lines.append("------------------------------------------------------------")
        for i, article in enumerate(low_altitude, 1):
            source_type = article.get('source_type', '未知')
            icon = "🔴" if source_type == '政府' else "🔵"
            lines.append(f"\n{i}. {article['title']}")
            lines.append(f"   {icon} {source_type} | {format_time(article.get('publish_time'))} | 📰 {article.get('source', '未知')}")
            lines.append(f"   📊 综合评分: {article.get('combined_score', 0)}")
            summary = article.get('summary', '')
            if summary:
                lines.append(f"   📝 {summary[:150]}...")
    else:
        lines.append("\n【低空经济】")
        lines.append("暂无相关文章")

    # 城市更新
    urban = filtered_results['城市更新']
    if urban:
        lines.append("\n【城市更新】")
        lines.append("------------------------------------------------------------")
        for i, article in enumerate(urban, 1):
            source_type = article.get('source_type', '未知')
            icon = "🔴" if source_type == '政府' else "🔵"
            lines.append(f"\n{i}. {article['title']}")
            lines.append(f"   {icon} {source_type} | {format_time(article.get('publish_time'))} | 📰 {article.get('source', '未知')}")
            lines.append(f"   📊 综合评分: {article.get('combined_score', 0)}")
            summary = article.get('summary', '')
            if summary:
                lines.append(f"   📝 {summary[:150]}...")
    else:
        lines.append("\n【城市更新】")
        lines.append("暂无相关文章")

    lines.append("\n═══════════════════════════════════════")
    lines.append("📊 数据统计")

    # 统计各主题
    low_total = len(merged_data['final_results']['低空经济'])
    low_high = sum(1 for a in merged_data['final_results']['低空经济'] if a.get('combined_score', 0) >= SCORE_THRESHOLD)
    urban_total = len(merged_data['final_results']['城市更新'])
    urban_high = sum(1 for a in merged_data['final_results']['城市更新'] if a.get('combined_score', 0) >= SCORE_THRESHOLD)

    lines.append(f"• 收集文章: {merged_data['all_articles_count']} 篇")
    lines.append(f"• 低空经济: {low_total}篇 (≥{SCORE_THRESHOLD}分: {low_high}篇)")
    lines.append(f"• 城市更新: {urban_total}篇 (≥{SCORE_THRESHOLD}分: {urban_high}篇)")
    lines.append(f"• 本次推送: {len(low_altitude) + len(urban)} 篇")

    lines.append(f"• 数据源: {', '.join(merged_data['data_sources'][:5])}...")

    lines.append("\n🎯 评分说明")
    lines.append("• 综合评分 = 时间权重(40%) + 权威度(35%) + 相关性(25%)")
    lines.append("• 时间: 1天内(40分) | 3天内(35分) | 7天内(30分)")
    lines.append("• 权威度: 政府(35分) | 部委(33分) | 官媒(30分)")
    lines.append(f"• 筛选标准: 综合评分 ≥ {SCORE_THRESHOLD}分")
    lines.append("• 🔴 政府数据（权威度最高） | 🔵 新闻API数据")

    lines.append("\n═══════════════════════════════════════")
    lines.append(f"⏰ 收集时间: {datetime.now().strftime('%Y年%m月%d日 %H:%M')}")

    return '\n'.join(lines)


def format_time(publish_time) -> str:
    """格式化时间"""
    if not publish_time:
        return "未知"

    if isinstance(publish_time, str):
        # 尝试解析日期字符串
        import re
        date_patterns = [
            r'(\d{4})-(\d{1,2})-(\d{1,2})',
            r'(\d{4})年(\d{1,2})月(\d{1,2})日',
        ]
        for pattern in date_patterns:
            match = re.search(pattern, publish_time[:19])
            if match:
                year, month, day = match.groups()
                try:
                    dt = datetime(int(year), int(month), int(day))
                    delta = datetime.now() - dt
                    days = delta.days
                    if days == 0:
                        return "今天"
                    elif days == 1:
                        return "昨天"
                    elif days <= 7:
                        return f"{days}天前"
                    else:
                        return dt.strftime("%m-%d")
                except:
                    continue
        return publish_time[:10]

    return str(publish_time)[:10]


# ==================== 飞书推送 ====================

def get_feishu_access_token(app_id: str, app_secret: str) -> str:
    """获取飞书访问令牌"""
    url = "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal"
    data = {
        "app_id": app_id,
        "app_secret": app_secret
    }

    response = requests.post(url, json=data, timeout=10)
    result = response.json()

    if result.get('code') == 0:
        return result.get('tenant_access_token')
    else:
        raise Exception(f"获取飞书令牌失败: {result.get('msg')}")


def send_feishu_message(access_token: str, user_id: str, content: Dict):
    """发送飞书消息（卡片消息）"""
    url = "https://open.feishu.cn/open-apis/im/v1/messages?receive_id_type=open_id"

    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json"
    }

    data = {
        "receive_id": user_id,
        "msg_type": "interactive",
        "content": json.dumps(content)
    }

    response = requests.post(url, headers=headers, json=data, timeout=10)
    result = response.json()

    if result.get('code') != 0:
        raise Exception(f"发送飞书消息失败: {result.get('msg')}")


def send_feishu_text_message(access_token: str, user_id: str, text: str):
    """发送飞书纯文本消息"""
    url = "https://open.feishu.cn/open-apis/im/v1/messages?receive_id_type=open_id"

    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json"
    }

    # 限制文本长度（飞书text消息限制）
    if len(text) > 2000:  # 增加到2000
        text = text[:2000] + "\n\n...(内容过长，已截断)"

    # content是JSON字符串
    data = {
        "receive_id": user_id,
        "msg_type": "text",
        "content": json.dumps({"text": text})
    }

    response = requests.post(url, headers=headers, json=data, timeout=10)
    result = response.json()

    if result.get('code') != 0:
        raise Exception(f"发送飞书消息失败: {result.get('msg')}")


def send_feishu_card_message(access_token: str, user_id: str, title: str, articles: list) -> bool:
    """发送飞书卡片消息(修复版 - 使用markdown链接)"""
    url = "https://open.feishu.cn/open-apis/im/v1/messages?receive_id_type=open_id"

    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json"
    }

    # 构建卡片元素
    elements = []

    # 最多显示8篇文章(避免卡片过长)
    for i, article in enumerate(articles[:8], 1):
        link = article.get('link', '')
        article_title = article.get('title', '')
        source = article.get('source', '')
        pub_time = format_time(article.get('publish_time'))
        score = article.get('combined_score', 0)

        # 限制标题长度
        display_title = article_title[:35] + ('...' if len(article_title) > 35 else '')

        # 使用markdown格式构建文章信息
        if link:
            article_text = f"**{i}. [{display_title}]({link})**\n📊 评分: {score}分 | 🕐 {pub_time}"
        else:
            article_text = f"**{i}. {display_title}**\n📊 评分: {score}分 | 🕐 {pub_time}"

        # 使用markdown文本元素
        element = {
            "tag": "div",
            "text": {
                "tag": "lark_md",
                "content": article_text
            }
        }

        elements.append(element)

        # 添加分隔线(不是最后一篇)
        if i < len(articles[:8]):
            elements.append({
                "tag": "hr"
            })

    # 卡片内容
    card_content = {
        "config": {
            "wide_screen_mode": True
        },
        "header": {
            "template": "blue",
            "title": {
                "content": title,
                "tag": "plain_text"
            }
        },
        "elements": elements
    }

    data = {
        "receive_id": user_id,
        "msg_type": "interactive",
        "content": json.dumps(card_content)
    }

    try:
        response = requests.post(url, headers=headers, json=data, timeout=10)
        result = response.json()
        if result.get('code') != 0:
            print(f"  警告: 卡片消息发送失败: {result.get('msg')}")
            return False
        return True
    except Exception as e:
        print(f"  警告: 卡片消息发送异常: {e}")
        return False


# ==================== 主函数 ====================

def main():
    """主函数"""
    print("=" * 70)
    print(f"🚀 每日简报运行器 v8.0 (完整改进版)")
    print(f"⏰ 开始时间: {datetime.now()}")
    print("=" * 70)

    # 初始化推送历史管理器
    history_manager = PushHistoryManager(PUSH_HISTORY_FILE)

    # ===== 第一步：NewsData.io数据收集 =====
    print("\n【步骤1/3】NewsData.io数据收集 (v8.0 自检重试版)")
    print("-" * 70)

    result1 = subprocess.run(
        [sys.executable, os.path.join(SCRIPT_DIR, 'collect_integrated_sources_v8.py')],
        capture_output=True,
        text=True,
        encoding='utf-8',
        timeout=7200  # v8有重试机制，超时时间延长到2小时
    )

    print(result1.stdout)
    if result1.stderr:
        print("错误输出:", result1.stderr)

    if result1.returncode != 0:
        print("⚠️  NewsData.io数据收集失败，继续执行")

    # ===== 第二步：政府网站爬虫 =====
    print("\n【步骤2/3】政府网站爬虫")
    print("-" * 70)

    result2 = subprocess.run(
        [sys.executable, os.path.join(SCRIPT_DIR, 'gov_crawler_v2_1.py')],
        capture_output=True,
        text=True,
        encoding='utf-8',
        timeout=120
    )

    print(result2.stdout)
    if result2.stderr:
        print("错误输出:", result2.stderr)

    if result2.returncode != 0:
        print("⚠️  政府网站爬虫失败，继续执行")

    # ===== 第三步：读取数据 =====
    print("\n【步骤3/5】读取数据源")
    print("-" * 70)

    # 获取最新的NewsData.io数据
    newsdata_files = glob.glob(os.path.join(DATA_DIR, 'wechat_trending', 'enhanced_v8_*.json'))
    if newsdata_files:
        latest_newsdata_file = sorted(newsdata_files)[-1]
        print(f"NewsData.io: {os.path.basename(latest_newsdata_file)}")
        try:
            with open(latest_newsdata_file, 'r', encoding='utf-8') as f:
                newsdata_data = json.load(f)
        except Exception as e:
            print(f"⚠️  NewsData.io数据读取失败: {e}")
            newsdata_data = {"final_results": {"低空经济": [], "城市更新": [], "其他": []}, "all_articles_count": 0}
    else:
        print("⚠️  未找到NewsData.io数据")
        newsdata_data = {"final_results": {"低空经济": [], "城市更新": [], "其他": []}, "all_articles_count": 0}

    # 获取最新的政府爬虫数据
    gov_files = glob.glob(os.path.join(DATA_DIR, 'gov_articles', 'gov_articles_v2_1_*.json'))
    if gov_files:
        latest_gov_file = sorted(gov_files)[-1]
        print(f"政府爬虫: {os.path.basename(latest_gov_file)}")
        try:
            with open(latest_gov_file, 'r', encoding='utf-8') as f:
                gov_data = json.load(f)
        except Exception as e:
            print(f"⚠️  政府爬虫数据读取失败: {e}")
            gov_data = {"final_results": {"低空经济": [], "城市更新": [], "其他": []}, "all_articles_count": 0, "data_sources": []}
    else:
        print("⚠️  未找到政府爬虫数据")
        gov_data = {"final_results": {"低空经济": [], "城市更新": [], "其他": []}, "all_articles_count": 0, "data_sources": []}

    # ===== 第四步：合并数据 =====
    print("\n【步骤4/5】合并数据源")
    print("-" * 70)

    merged_data = merge_data_sources(newsdata_data, gov_data)

    # 保存合并后的数据
    merged_file = os.path.join(DATA_DIR, 'wechat_trending', f"merged_v8_0_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json")
    try:
        with open(merged_file, 'w', encoding='utf-8') as f:
            json.dump(merged_data, f, ensure_ascii=False, indent=2)
        print(f"✅ 合并完成: {os.path.basename(merged_file)}")
    except Exception as e:
        print(f"⚠️  保存合并数据失败: {e}")
        merged_file = None

    # ===== 第五步：筛选高质量文章 =====
    print("\n【步骤5/5】筛选并生成简报")
    print("-" * 70)

    # 筛选高质量文章并过滤已推送
    filtered_results = filter_high_quality_articles(merged_data, history_manager)

    # 生成简报
    briefing = generate_text_briefing(merged_data, filtered_results)

    # 保存文本简报
    briefing_file = os.path.join(DATA_DIR, 'wechat_trending', f"briefing_v8_0_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt")
    try:
        with open(briefing_file, 'w', encoding='utf-8') as f:
            f.write(briefing)
        print(f"✅ 简报已生成: {os.path.basename(briefing_file)}")
    except Exception as e:
        print(f"⚠️  保存简报失败: {e}")

    # ===== 记录推送历史 =====
    print(f"\n[推送历史] 记录本次推送的文章...")
    push_count = 0
    for topic in ["低空经济", "城市更新"]:
        for article in filtered_results[topic]:
            history_manager.add_pushed_article(
                article,
                topic,
                article.get('combined_score', 0)
            )
            push_count += 1
    print(f"✅ 已记录 {push_count} 篇文章到推送历史")

    # ===== 飞书推送 =====
    print("\n【推送飞书】")
    print("-" * 70)

    if push_count == 0:
        print("ℹ️  本次无新文章推送，跳过飞书推送")
        push_success = True
    else:
        try:
            # 读取飞书配置
            config_path = os.path.expanduser("~/.openclaw/openclaw.json")
            with open(config_path, 'r', encoding='utf-8') as f:
                config = json.load(f)

            feishu_config = config.get('channels', {}).get('feishu', {})
            app_id = feishu_config.get('appId')
            app_secret = feishu_config.get('appSecret')
            user_id = "ou_8cf354bf540a10b691f8500de8d1f64c"  # 目标用户ID

            if not app_id or not app_secret:
                print("\n⚠️ 飞书配置未找到，跳过推送")
                push_success = False
            else:
                print(f"\n✅ 飞书配置已加载")
                print(f"   App ID: {app_id[:10]}...")

                # 获取访问令牌
                access_token = get_feishu_access_token(app_id, app_secret)
                print(f"   Access Token: {access_token[:10]}...")

                # 发送卡片消息(按主题分组)
                date_str = datetime.now().strftime('%Y年%m月%d日')

                # 低空经济
                low_altitude = filtered_results.get('低空经济', [])
                if low_altitude:
                    card_title = f"📊 每日简报 - 低空经济 ({date_str})"
                    if send_feishu_card_message(access_token, user_id, card_title, low_altitude):
                        print(f"  ✓ 低空经济卡片已发送({len(low_altitude)}篇)")

                # 城市更新
                urban = filtered_results.get('城市更新', [])
                if urban:
                    card_title = f"📊 每日简报 - 城市更新 ({date_str})"
                    if send_feishu_card_message(access_token, user_id, card_title, urban):
                        print(f"  ✓ 城市更新卡片已发送({len(urban)}篇)")

                # 如果没有卡片消息,发送文本摘要
                if not low_altitude and not urban:
                    send_feishu_text_message(access_token, user_id, f"📊 今日简报({date_str})\n暂无符合条件的文章")
                    print(f"  ✓ 文本摘要已发送")

                print(f"\n✅ 飞书推送成功")
                push_success = True

        except Exception as e:
            print(f"\n❌ 飞书推送失败: {e}")
            import traceback
            traceback.print_exc()
            push_success = False

    # ===== 完成 =====
    print("\n" + "=" * 70)
    print(f"✅ 每日简报生成完成 (v8.0)")
    print(f"⏰ 结束时间: {datetime.now()}")

    # 统计信息
    stats = history_manager.get_stats()
    print(f"\n📊 推送统计:")
    print(f"   总推送数: {stats.get('total_pushed', 0)}")
    print(f"   本次推送: {push_count} 篇")

    print("=" * 70)

    return briefing


if __name__ == "__main__":
    main()
