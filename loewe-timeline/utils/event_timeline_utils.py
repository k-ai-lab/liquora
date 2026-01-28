"""
活动时间轴生成和发送工具
"""
import sys
import os
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from pymongo import MongoClient

# 添加 kaytune-db 路径以便导入 mongodb_event
# 从 liquora/ 目录回到 kaytune/ 根目录，然后进入 kaytune-db/loewe/
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'kaytune-db', 'loewe'))
from mongodb_event import get_mongodb_client

logger = logging.getLogger(__name__)

# MongoDB 配置（从环境变量获取）
MONGODB_USERNAME = os.getenv('INFO_DEPT_USERNAME')
MONGODB_PASSWORD = os.getenv('INFO_DEPT_PASSWORD')
MONGODB_HOST = os.getenv('MONGODB_HOST')
MONGODB_PORT = os.getenv('MONGODB_PORT')
MONGODB_DATABASE = os.getenv('MONGODB_DATABASE')
MONGODB_AUTH_SOURCE = os.getenv('MONGODB_AUTH_SOURCE')
MONGODB_COLLECTION_EVENT = os.getenv('MONGODB_COLLECTION_EVENT')


def get_all_events(
    platform: str = "tmall",
    store_name: str = "loewe",
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    event_name: Optional[str] = None,
    event_name_pattern: Optional[str] = None,
    include_past_events: bool = False
) -> List[Dict[str, Any]]:
    """
    查询活动，按开始时间排序
    
    Args:
        platform: 平台名称，如 "tmall"
        store_name: 店铺名称，如 "loewe"
        start_date: 查询开始日期（可选），只返回在此日期之后的活动
        end_date: 查询结束日期（可选），只返回在此日期之前的活动
        event_name: 活动名称（精确匹配，可选）
        event_name_pattern: 活动名称模式（模糊匹配，支持正则表达式，可选）
                          例如："年中大促" 或 ".*大促.*" 用于正则匹配
        include_past_events: 是否包含已结束的活动（默认False，只返回活动结束时间晚于今天的活动）
    
    Returns:
        List[Dict]: 活动列表，每个活动包含：
            - event_name: 活动名称
            - event_start_date: 活动开始时间
            - event_end_date: 活动结束时间
            - warmup_start_date: 预热开始时间（如果有）
    
    注意：
        - 默认只返回活动结束时间晚于今天的活动（未结束的活动）
        - 如果同时提供 event_name 和 event_name_pattern，event_name 优先（精确匹配）
        - 如果都不提供，返回所有匹配 platform 和 store_name 的未结束活动
    """
    import re
    client = None
    try:
        client = get_mongodb_client()
        db = client[MONGODB_DATABASE]
        collection = db[MONGODB_COLLECTION_EVENT]
        
        # 获取今天的日期（只比较日期部分，不比较时间）
        today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        
        # 构建查询条件
        query = {
            "platform": platform,
            "store_name": store_name
        }
        
        # 默认只返回活动结束时间晚于今天的活动
        if not include_past_events:
            query["event_end_date"] = {"$gt": today}
        
        # 如果指定了活动名称（精确匹配）
        if event_name:
            query["event_name"] = event_name
        # 如果指定了活动名称模式（模糊匹配）
        elif event_name_pattern:
            # 使用正则表达式进行模糊匹配
            query["event_name"] = {"$regex": event_name_pattern, "$options": "i"}  # i 表示不区分大小写
        
        # 如果指定了日期范围，添加日期过滤
        if start_date or end_date:
            date_query = {}
            if start_date:
                # 查询结束日期在开始日期之后的活动
                if "event_end_date" in query:
                    # 如果已经有 event_end_date 条件，需要合并
                    if isinstance(query["event_end_date"], dict):
                        query["event_end_date"]["$gte"] = start_date
                    else:
                        date_query["event_end_date"] = {"$gte": start_date}
                else:
                    date_query["event_end_date"] = {"$gte": start_date}
            if end_date:
                # 查询开始日期在结束日期之前的活动
                date_query["event_start_date"] = {"$lte": end_date}
            query.update(date_query)
        
        # 查询并排序
        events = list(collection.find(query).sort("event_start_date", 1))
        
        # 格式化结果
        result = []
        for event in events:
            result.append({
                "event_name": event.get("event_name", ""),
                "event_start_date": event.get("event_start_date"),
                "event_end_date": event.get("event_end_date"),
                "warmup_start_date": event.get("warmup_start_date")
            })
        
        # 再次过滤：确保只返回活动结束时间晚于今天的活动（如果 include_past_events=False）
        if not include_past_events:
            today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
            filtered_result = []
            for event in result:
                event_end = event.get("event_end_date")
                if event_end:
                    # 转换为 date 对象进行比较
                    if isinstance(event_end, datetime):
                        end_date = event_end.date()
                    else:
                        end_date = event_end
                    today_date = today.date()
                    # 只保留结束时间晚于今天的活动
                    if end_date > today_date:
                        filtered_result.append(event)
            result = filtered_result
        
        logger.info(f"查询到 {len(result)} 个活动" + (f"（活动名称: {event_name or event_name_pattern}）" if (event_name or event_name_pattern) else "") + ("" if include_past_events else "（仅未结束的活动）"))
        return result
        
    except Exception as e:
        logger.error(f"查询活动失败: {str(e)}")
        raise
    finally:
        if client:
            client.close()


def generate_timeline_text(events: List[Dict[str, Any]]) -> str:
    """
    生成活动时间轴的文本格式
    
    Args:
        events: 活动列表
    
    Returns:
        str: 格式化的时间轴文本
    """
    if not events:
        return "📅 **今日活动时间轴**\n\n暂无活动安排。"
    
    today = datetime.now().date()
    timeline_parts = ["📅 **活动时间轴**\n"]
    
    # 按日期分组活动
    upcoming_events = []
    ongoing_events = []
    past_events = []
    
    for event in events:
        event_start = event["event_start_date"]
        event_end = event["event_end_date"]
        warmup_start = event.get("warmup_start_date")
        
        # 转换为 date 对象
        if isinstance(event_start, datetime):
            start_date = event_start.date()
        else:
            start_date = event_start
        
        if isinstance(event_end, datetime):
            end_date = event_end.date()
        else:
            end_date = event_end
        
        if warmup_start and isinstance(warmup_start, datetime):
            warmup_date = warmup_start.date()
        elif warmup_start:
            warmup_date = warmup_start
        else:
            warmup_date = None
        
        # 判断活动状态
        if end_date < today:
            past_events.append((event, start_date, end_date, warmup_date))
        elif start_date <= today <= end_date:
            ongoing_events.append((event, start_date, end_date, warmup_date))
        else:
            upcoming_events.append((event, start_date, end_date, warmup_date))
    
    # 生成进行中的活动
    if ongoing_events:
        timeline_parts.append("\n🔥 **进行中的活动**\n")
        for event, start_date, end_date, warmup_date in ongoing_events:
            event_name = event["event_name"]
            days_left = (end_date - today).days
            timeline_parts.append(f"• **{event_name}**")
            timeline_parts.append(f"  📍 活动期: {start_date.strftime('%Y-%m-%d')} 至 {end_date.strftime('%Y-%m-%d')}")
            if days_left >= 0:
                timeline_parts.append(f"  ⏰ 剩余 {days_left} 天")
            if warmup_date:
                timeline_parts.append(f"  🔥 预热期: {warmup_date.strftime('%Y-%m-%d')} 至 {start_date.strftime('%Y-%m-%d')}")
            timeline_parts.append("")
    
    # 生成即将开始的活动
    if upcoming_events:
        timeline_parts.append("\n📌 **即将开始的活动**\n")
        for event, start_date, end_date, warmup_date in upcoming_events:
            event_name = event["event_name"]
            days_until = (start_date - today).days
            timeline_parts.append(f"• **{event_name}**")
            timeline_parts.append(f"  📍 活动期: {start_date.strftime('%Y-%m-%d')} 至 {end_date.strftime('%Y-%m-%d')}")
            if days_until > 0:
                timeline_parts.append(f"  ⏰ 还有 {days_until} 天开始")
            elif days_until == 0:
                timeline_parts.append(f"  ⏰ 今天开始！")
            if warmup_date:
                warmup_days = (warmup_date - today).days
                if warmup_days <= 0:
                    timeline_parts.append(f"  🔥 预热期: {warmup_date.strftime('%Y-%m-%d')} 至 {start_date.strftime('%Y-%m-%d')} (进行中)")
                else:
                    timeline_parts.append(f"  🔥 预热期: {warmup_date.strftime('%Y-%m-%d')} 至 {start_date.strftime('%Y-%m-%d')} (还有 {warmup_days} 天)")
            timeline_parts.append("")
    
    # 生成已结束的活动（只显示最近结束的，如果 include_past_events=True）
    # 注意：默认情况下 past_events 应该是空的，因为默认只返回未结束的活动
    if past_events:
        recent_past = sorted(past_events, key=lambda x: x[2], reverse=True)[:3]  # 只显示最近3个
        timeline_parts.append("\n📜 **最近结束的活动**\n")
        for event, start_date, end_date, warmup_date in recent_past:
            event_name = event["event_name"]
            days_ago = (today - end_date).days
            timeline_parts.append(f"• **{event_name}**")
            timeline_parts.append(f"  📍 活动期: {start_date.strftime('%Y-%m-%d')} 至 {end_date.strftime('%Y-%m-%d')}")
            timeline_parts.append(f"  ⏰ 已结束 {days_ago} 天")
            timeline_parts.append("")
    
    # 添加日期信息
    timeline_parts.insert(1, f"📆 日期: {today.strftime('%Y年%m月%d日')}\n")
    
    return "\n".join(timeline_parts)


def get_today_timeline(
    platform: str = "tmall",
    store_name: str = "loewe",
    days_ahead: int = 90,
    event_name: Optional[str] = None,
    event_name_pattern: Optional[str] = None,
    include_past_events: bool = False
) -> str:
    """
    获取今天的活动时间轴
    默认只返回活动结束时间晚于今天的活动（未结束的活动）
    
    Args:
        platform: 平台名称
        store_name: 店铺名称
        days_ahead: 查询未来多少天的活动（可选，主要用于限制查询范围）
        event_name: 活动名称（精确匹配，可选）。如果提供，只返回该活动的时间轴
        event_name_pattern: 活动名称模式（模糊匹配，支持正则表达式，可选）
                          例如："年中大促" 或 ".*大促.*" 用于正则匹配
        include_past_events: 是否包含已结束的活动（默认False，只返回活动结束时间晚于今天的活动）
    
    Returns:
        str: 格式化的时间轴文本
    
    示例:
        # 查询所有未结束的活动（活动结束时间晚于今天）
        get_today_timeline()
        
        # 查询特定活动（精确匹配，且未结束）
        get_today_timeline(event_name="年中大促")
        
        # 查询包含"大促"的所有未结束活动（模糊匹配）
        get_today_timeline(event_name_pattern=".*大促.*")
    """
    today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    
    # 查询未结束的活动（活动结束时间晚于今天）
    # 默认 include_past_events=False，所以只会返回 event_end_date > today 的活动
    events = get_all_events(
        platform=platform,
        store_name=store_name,
        event_name=event_name,
        event_name_pattern=event_name_pattern,
        include_past_events=include_past_events
    )
    
    # 按开始时间排序
    events.sort(key=lambda x: x["event_start_date"])
    
    return generate_timeline_text(events)


if __name__ == "__main__":
    # 测试
    from dotenv import load_dotenv
    load_dotenv()
    
    timeline = get_today_timeline()
    print(timeline)

