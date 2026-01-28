"""
Liquora 事件数据库操作模块
提供活动时间轴相关的数据库操作函数
"""
import os
import logging
import datetime
from typing import Optional, List, Dict, Any
from dotenv import load_dotenv
# 支持直接运行和作为包导入
try:
    from .db import get_mongo_client, MONGODB_DATABASE, MONGODB_COLLECTION_EVENT, get_event_collection2
except ImportError:
    from db import get_mongo_client, MONGODB_DATABASE, MONGODB_COLLECTION_EVENT, get_event_collection2

# 从.env文件加载环境变量
load_dotenv(override=True)

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


def parse_iso_datetime(time_str) -> Optional[datetime.datetime]:
    """
    解析 ISO 8601 格式的时间字符串或 datetime 对象
    
    支持格式：
    - "2026-01-06T00:00:00"
    - "2026-01-06T00:00:00Z"
    - "2026-01-06 00:00:00"
    - "2026-01-06"
    - "2026-01-12T12-00-00" (异常格式，使用 - 代替 :)
    - datetime 对象（直接返回）
    
    Args:
        time_str: 时间字符串或 datetime 对象
    
    Returns:
        datetime.datetime 或 None
    """
    if not time_str:
        return None
    
    if isinstance(time_str, datetime.datetime):
        return time_str
    
    if isinstance(time_str, str):
        try:
            # 处理异常格式: "2026-01-12T12-00-00" (使用 - 代替 :)
            if 'T' in time_str and time_str.count('-') >= 3:
                # 检查是否是异常格式
                parts = time_str.split('T')
                if len(parts) == 2 and '-' in parts[1] and ':' not in parts[1]:
                    # 将时间部分的 - 替换为 :
                    time_part = parts[1].replace('-', ':')
                    time_str = f"{parts[0]}T{time_part}"
            
            # 处理 ISO 8601 格式: "2026-01-06T00:00:00" 或 "2026-01-06T00:00:00Z"
            time_str_clean = time_str.replace('Z', '+00:00')
            # 如果没有时区信息，添加
            if '+' not in time_str_clean and '-' not in time_str_clean[-6:]:
                if 'T' in time_str_clean and time_str_clean.count(':') >= 2:
                    time_str_clean = time_str_clean + '+00:00'
            return datetime.datetime.fromisoformat(time_str_clean)
        except ValueError:
            # 尝试其他格式
            try:
                return datetime.datetime.strptime(time_str, "%Y-%m-%d %H:%M:%S")
            except:
                try:
                    return datetime.datetime.strptime(time_str, "%Y-%m-%d")
                except:
                    logger.warning(f"无法解析时间格式: {time_str}")
                    return None
    
    return None


def parse_datetime(date_str: str) -> datetime.datetime:
    """
    解析日期字符串，支持两种格式：
    1. YYYY-MM-DD
    2. YYYY-MM-DD HH:MM:SS

    参数:
        date_str (str): 日期字符串

    返回:
        datetime.datetime: 解析后的datetime对象
    """
    try:
        return datetime.datetime.strptime(date_str, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        try:
            return datetime.datetime.strptime(date_str, "%Y-%m-%d")
        except ValueError:
            raise ValueError(
                f"日期格式错误: {date_str}，支持的格式为 'YYYY-MM-DD' 或 'YYYY-MM-DD HH:MM:SS'")


def insert_event(
    platform: str,
    store_name: str,
    event_start_date: str,
    event_end_date: str,
    event_name: str,
    warmup_start_date: str = None,
    is_pre_event: str = ""
) -> None:
    """
    插入或更新店铺活动信息。

    参数:
        platform (str): 平台名称，如 "tmall"
        store_name (str): 店铺名称，如 "liquora"
        event_start_date (str): 活动开始时间，格式 "YYYY-MM-DD" 或 "YYYY-MM-DD HH:MM:SS"
        event_end_date (str): 活动结束时间，格式 "YYYY-MM-DD" 或 "YYYY-MM-DD HH:MM:SS"
        event_name (str): 活动名称
        warmup_start_date (str, 可选): 预热期开始时间，格式 "YYYY-MM-DD" 或 "YYYY-MM-DD HH:MM:SS"，如果不提供则无预热期
        is_pre_event (str, 可选): 是否为预售活动
    """
    client = None
    try:
        client = get_mongo_client()
        db = client[MONGODB_DATABASE]
        collection = db[MONGODB_COLLECTION_EVENT]

        # 转换日期字符串为datetime对象
        event_start = parse_datetime(event_start_date)
        event_end = parse_datetime(event_end_date)

        # 构建查询条件（支持两种结构）
        query = {
            "platform": platform,
            "$or": [
                {"event_name": event_name},
                {"campaign_info.campaign_name": event_name}
            ]
        }
        
        # 如果提供了 store_name，添加到查询中（如果文档有此字段）
        # 注意：store_beta 集合可能没有此字段

        # 构建要更新的数据（使用标准结构）
        event_data = {
            "platform": platform,
            "event_start_date": event_start,
            "event_end_date": event_end,
            "event_name": event_name,
        }
        
        # 如果提供了 store_name，添加到数据中
        if store_name:
            event_data["store_name"] = store_name

        # 只有在提供了预热期开始时间时才添加预热期相关字段
        if warmup_start_date:
            warmup_start = parse_datetime(warmup_start_date)
            event_data.update({
                "warmup_start_date": warmup_start
            })

        # 使用update_one进行更新，如果不存在则插入
        result = collection.update_one(
            query,
            {
                "$set": event_data,
            },
            upsert=True
        )

        if result.modified_count > 0:
            logging.info(f"更新了已存在的活动文档: {platform}, {event_name}")
        elif result.upserted_id:
            logging.info(f"创建了新的活动文档: {platform}, {event_name}")

        if warmup_start_date:
            logging.info(
                f"预热期: {warmup_start.strftime('%Y-%m-%d')} 至 {event_start.strftime('%Y-%m-%d')}")
        logging.info(
            f"活动期: {event_start.strftime('%Y-%m-%d')} 至 {event_end.strftime('%Y-%m-%d')}")

    except Exception as e:
        logging.error(f"更新活动信息失败: {str(e)}")
        raise
    # 注意：不要关闭 client，因为使用的是单例模式


def query_events(
    platform: str,
    store_name: str,
    event_name: Optional[str] = None,
    event_name_pattern: Optional[str] = None,
    include_past_events: bool = False
) -> List[Dict[str, Any]]:
    """
    查询活动列表
    默认只返回活动结束时间晚于今天的活动（未结束的活动）
    
    支持两种数据结构：
    1. 标准结构：event_name, event_start_date, event_end_date
    2. 产品结构：campaign_info.campaign_name, campaign_info.campaign_start_time, campaign_info.campaign_end_time
    
    Args:
        platform: 平台名称，如 "tmall" 或 "天猫U先"
        store_name: 店铺名称，如 "liquora"（可选，如果文档中没有此字段）
        event_name: 活动名称（精确匹配，可选）
        event_name_pattern: 活动名称模式（模糊匹配，支持正则表达式，可选）
        include_past_events: 是否包含已结束的活动（默认False）
    
    Returns:
        List[Dict]: 活动列表
    """
    client = None
    try:
        client = get_mongo_client()
        db = client[MONGODB_DATABASE]
        collection = db[MONGODB_COLLECTION_EVENT]
        
        # 获取今天的日期（只比较日期部分，不比较时间）
        today = datetime.datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        
        # 构建查询条件
        query = {}
        
        # 平台匹配（支持直接匹配或嵌套在 campaign_info 中）
        if platform:
            # 尝试直接匹配 platform 字段
            query["platform"] = platform
        
        # 店铺名称（如果文档中有此字段）
        if store_name:
            # 尝试匹配 store_name 字段（如果存在）
            pass  # store_beta 集合可能没有 store_name 字段
        
        # 活动名称过滤
        if event_name:
            # 尝试两种结构
            query["$or"] = [
                {"event_name": event_name},
                {"campaign_info.campaign_name": event_name}
            ]
        elif event_name_pattern:
            query["$or"] = [
                {"event_name": {"$regex": event_name_pattern, "$options": "i"}},
                {"campaign_info.campaign_name": {"$regex": event_name_pattern, "$options": "i"}}
            ]
        
        # 查询所有文档
        events = list(collection.find(query))
        
        # 格式化结果并过滤日期
        result = []
        for event in events:
            # 尝试从两种结构中提取数据
            # 结构1: 标准结构
            if "event_name" in event:
                event_name_val = event.get("event_name", "")
                event_start = event.get("event_start_date")
                event_end = event.get("event_end_date")
                warmup_start = event.get("warmup_start_date")
            # 结构2: 产品结构（campaign_info）
            elif "campaign_info" in event:
                campaign_info = event.get("campaign_info", {})
                event_name_val = campaign_info.get("campaign_name", "")
                # 处理时间字段（可能是字符串格式）
                start_time_str = campaign_info.get("campaign_start_time")
                end_time_str = campaign_info.get("campaign_end_time")
                registration_time_str = campaign_info.get("registration_time")
                
                # 转换字符串为 datetime（使用统一的解析函数）
                event_start = parse_iso_datetime(start_time_str)
                event_end = parse_iso_datetime(end_time_str)
                warmup_start = parse_iso_datetime(registration_time_str)
            else:
                # 跳过不符合结构的文档
                continue
            
            # 日期过滤：只返回未结束的活动
            if not include_past_events and event_end:
                if isinstance(event_end, datetime.datetime):
                    if event_end.date() <= today.date():
                        continue  # 跳过已结束的活动
                elif isinstance(event_end, str):
                    try:
                        end_dt = datetime.datetime.fromisoformat(event_end.replace('Z', '+00:00'))
                        if end_dt.date() <= today.date():
                            continue
                    except:
                        pass  # 如果解析失败，保留该活动
            
            # 构建返回结果，包含商品信息
            event_result = {
                "event_name": event_name_val,
                "event_start_date": event_start,
                "event_end_date": event_end,
                "warmup_start_date": warmup_start
            }
            
            # 添加商品信息（如果存在）
            if "product_info" in event:
                event_result["product_info"] = event.get("product_info", {})
            
            # 添加价格信息（如果存在）
            if "pricing" in event:
                event_result["pricing"] = event.get("pricing", {})
            
            # 添加材料状态（如果存在）
            if "materials" in event:
                event_result["materials"] = event.get("materials", {})
            
            result.append(event_result)
        
        # 按开始时间排序
        result.sort(key=lambda x: x.get("event_start_date") or datetime.datetime.min)
        
        logger.info(f"查询到 {len(result)} 个活动" + 
                   (f"（活动名称: {event_name or event_name_pattern}）" if (event_name or event_name_pattern) else "") + 
                   ("" if include_past_events else "（仅未结束的活动）"))
        
        return result
        
    except Exception as e:
        logger.error(f"查询活动失败: {str(e)}")
        raise
    # 注意：不要关闭 client，因为使用的是单例模式


def query_events_from_beta2(
    platform: str,
    store_name: str = "",
    include_past_events: bool = False
) -> List[Dict[str, Any]]:
    """
    从 store_beta2 集合查询活动列表
    支持新的嵌套结构：campaign_info.phases[].actions[]
    
    规则：商家报名结束时间晚于今天的都能展示在时间轴上
    
    Args:
        platform: 平台名称，如 "天猫"
        store_name: 店铺名称（可选，store_beta2 可能没有此字段）
        include_past_events: 是否包含已结束的活动（默认False）
    
    Returns:
        List[Dict]: 活动列表，每个活动包含：
            - event_name: 活动名称（campaign_name）
            - merchant_registration_start: 商家报名开始时间
            - merchant_registration_end: 商家报名结束时间
            - products: 商品列表，每个商品包含：
                - product_name: 商品名称（从 phase_name 或 action 推断）
                - product_registration_start: 商品报名开始时间
                - product_registration_end: 商品报名结束时间
                - phase_name: 所属阶段名称
    """
    client = None
    try:
        client = get_mongo_client()
        db = client[MONGODB_DATABASE]
        collection = get_event_collection2()
        
        # 获取今天的日期（只比较日期部分，不比较时间）
        today = datetime.datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        
        # 构建查询条件
        query = {}
        if platform:
            query["platform"] = platform
            logger.info(f"查询 store_beta2 集合，platform={platform}")
        else:
            logger.info(f"查询 store_beta2 集合，未指定 platform（查询所有）")
        
        # 查询所有文档
        events = list(collection.find(query))
        logger.info(f"从 store_beta2 集合找到 {len(events)} 个文档")
        
        # 格式化结果
        result = []
        for event in events:
            # 提取活动名称
            campaign_name = event.get("campaign_name", "")
            if not campaign_name:
                continue  # 跳过没有活动名称的文档
            
            # 提取 campaign_info
            campaign_info = event.get("campaign_info", {})
            phases = campaign_info.get("phases", [])
            
            # 查找商家报名时间
            merchant_registration_start = None
            merchant_registration_end = None
            
            # 查找所有商品报名信息
            products = []
            
            # 遍历所有 phases
            for phase in phases:
                phase_name = phase.get("phase_name", "")
                actions = phase.get("actions", [])
                
                # 遍历所有 actions
                for action in actions:
                    action_name = action.get("action_name", "")
                    start_time_str = action.get("start_time")
                    end_time_str = action.get("end_time")
                    
                    # 解析时间
                    start_time = parse_iso_datetime(start_time_str)
                    end_time = parse_iso_datetime(end_time_str)
                    
                    # 查找商家报名
                    if action_name == "商家报名":
                        merchant_registration_start = start_time
                        merchant_registration_end = end_time
                    
                    # 查找商品报名
                    elif action_name == "商品报名":
                        # 商品名称可以从 phase_name 推断，或者使用 action_name
                        # 如果 phase_name 包含商品相关信息，使用它；否则使用默认值
                        product_name = phase_name if phase_name else "商品报名"
                        
                        products.append({
                            "product_name": product_name,
                            "product_registration_start": start_time,
                            "product_registration_end": end_time,
                            "phase_name": phase_name
                        })
            
            # 规则：商家报名结束时间晚于今天的都能展示在时间轴上
            if merchant_registration_end:
                # 转换为 date 对象进行比较
                if isinstance(merchant_registration_end, datetime.datetime):
                    if merchant_registration_end.tzinfo:
                        merchant_end_date = merchant_registration_end.astimezone().date()
                    else:
                        merchant_end_date = merchant_registration_end.date()
                else:
                    merchant_end_date = merchant_registration_end
                
                # 检查是否满足条件：商家报名结束时间晚于今天
                if not include_past_events:
                    if merchant_end_date <= today.date():
                        continue  # 跳过商家报名已结束的活动
                
                # 构建返回结果
                event_result = {
                    "event_name": campaign_name,
                    "merchant_registration_start": merchant_registration_start,
                    "merchant_registration_end": merchant_registration_end,
                    "products": products,
                    "source": "store_beta2"  # 标记数据来源
                }
                
                # 添加其他字段（如果存在）
                if "platform" in event:
                    event_result["platform"] = event.get("platform")
                if "calendar_type" in event:
                    event_result["calendar_type"] = event.get("calendar_type")
                if "campaign_year" in event:
                    event_result["campaign_year"] = event.get("campaign_year")
                
                result.append(event_result)
        
        # 按商家报名开始时间排序
        result.sort(key=lambda x: x.get("merchant_registration_start") or datetime.datetime.min)
        
        logger.info(f"从 store_beta2 查询到 {len(result)} 个活动" + 
                   ("" if include_past_events else "（仅商家报名未结束的活动）"))
        
        return result
        
    except Exception as e:
        logger.error(f"从 store_beta2 查询活动失败: {str(e)}")
        raise
    # 注意：不要关闭 client，因为使用的是单例模式


def query_event_by_date(
    platform: str,
    store_name: str,
    query_date: datetime.datetime
) -> Dict[str, Any]:
    """
    查询指定时间点是否在某个活动的预热期间，并返回相关活动信息。
    
    支持两种数据结构：
    1. 标准结构：event_name, event_start_date, event_end_date, warmup_start_date
    2. 产品结构：campaign_info.campaign_name, campaign_info.campaign_start_time, 
                  campaign_info.campaign_end_time, campaign_info.registration_time
    
    参数:
        platform (str): 平台名称，如 "tmall" 或 "天猫U先"
        store_name (str): 店铺名称，如 "liquora"（可选）
        query_date (datetime): 查询时间点
    
    返回:
        Dict[str, Any]: 包含以下字段的字典：
            - is_warmup (bool): 是否在预热期间
            - is_event (bool): 是否在活动期间
            - event (Dict[str, Any]): 活动信息
    """
    client = None
    try:
        client = get_mongo_client()
        db = client[MONGODB_DATABASE]
        collection = db[MONGODB_COLLECTION_EVENT]

        # 构建查询条件
        base_query = {}
        if platform:
            base_query["platform"] = platform
        
        # 查询所有相关文档
        all_docs = list(collection.find(base_query))
        
        # 处理每个文档，检查是否在预热期或活动期
        for doc in all_docs:
            # 提取时间信息（支持两种结构）
            if "event_name" in doc:
                # 标准结构
                event_name = doc.get("event_name", "")
                event_start = doc.get("event_start_date")
                event_end = doc.get("event_end_date")
                warmup_start = doc.get("warmup_start_date")
            elif "campaign_info" in doc:
                # 产品结构
                campaign_info = doc.get("campaign_info", {})
                event_name = campaign_info.get("campaign_name", "")
                start_time_str = campaign_info.get("campaign_start_time")
                end_time_str = campaign_info.get("campaign_end_time")
                registration_time_str = campaign_info.get("registration_time")
                
                # 转换时间（使用统一的解析函数）
                event_start = parse_iso_datetime(start_time_str)
                event_end = parse_iso_datetime(end_time_str)
                warmup_start = parse_iso_datetime(registration_time_str)
                
                # 如果时间解析失败，跳过该文档
                if not event_start or not event_end:
                    continue
            else:
                continue  # 跳过不符合结构的文档
            
            if not event_start or not event_end:
                continue
            
            # 检查是否在预热期（registration_time 到 campaign_start_time）
            # 处理时区问题：统一转换为不带时区的 datetime 进行比较
            if warmup_start and event_start:
                # 如果有时区信息，转换为本地时间并移除时区
                warmup_dt = warmup_start.astimezone().replace(tzinfo=None) if warmup_start.tzinfo else warmup_start
                event_start_dt = event_start.astimezone().replace(tzinfo=None) if event_start.tzinfo else event_start
                query_dt = query_date.astimezone().replace(tzinfo=None) if query_date.tzinfo else query_date
                
                if warmup_dt <= query_dt < event_start_dt:
                    return {
                        "is_warmup": True,
                        "is_event": False,
                        "event": {
                            "event_name": event_name,
                            "event_start_date": event_start,
                            "event_end_date": event_end,
                            "warmup_start_date": warmup_start
                        }
                    }
            
            # 检查是否在活动期
            # 处理时区问题：统一转换为不带时区的 datetime 进行比较
            event_start_dt = event_start.astimezone().replace(tzinfo=None) if event_start.tzinfo else event_start
            event_end_dt = event_end.astimezone().replace(tzinfo=None) if event_end.tzinfo else event_end
            query_dt = query_date.astimezone().replace(tzinfo=None) if query_date.tzinfo else query_date
            
            if event_start_dt <= query_dt <= event_end_dt:
                return {
                    "is_warmup": False,
                    "is_event": True,
                    "event": {
                        "event_name": event_name,
                        "event_start_date": event_start,
                        "event_end_date": event_end,
                        "warmup_start_date": warmup_start
                    }
                }
        
        # 没有找到匹配的活动
        return {
            "is_warmup": False,
            "is_event": False,
            "event": {}
        }

    except Exception as e:
        logger.error(f"查询活动信息失败: {str(e)}")
        raise
    # 注意：不要关闭 client，因为使用的是单例模式


# 使用示例
if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv()
    
    # 示例1：插入活动
    insert_event(
        platform="tmall",
        store_name="liquora",
        event_start_date="2025-02-14",
        event_end_date="2025-02-20",
        event_name="情人节大促",
        warmup_start_date="2025-02-10"
    )
    
    # 示例2：查询所有未结束的活动
    events = query_events(platform="tmall", store_name="liquora")
    print(f"✅ 查询到 {len(events)} 个未结束的活动")
    for event in events[:3]:
        print(f"  - {event['event_name']}: {event['event_start_date']} 至 {event['event_end_date']}")
    
    # 示例3：查询指定日期的活动状态
    query_date = datetime.datetime(2025, 2, 11)
    result = query_event_by_date("tmall", "liquora", query_date)
    print(f"\n✅ 2025-02-11 活动状态: {result}")
