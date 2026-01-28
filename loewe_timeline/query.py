"""
Liquora 查询函数模块
提供高层次的查询接口，封装数据库操作
"""
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
# 支持直接运行和作为包导入
try:
    from .mongodb_event import query_events, query_event_by_date, query_events_from_beta2
except ImportError:
    from mongodb_event import query_events, query_event_by_date, query_events_from_beta2

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


def get_event_timeline(
    platform: str = "tmall",
    store_name: str = "liquora",
    event_name: Optional[str] = None,
    event_name_pattern: Optional[str] = None,
    include_past_events: bool = False
) -> List[Dict[str, Any]]:
    """
    查询活动时间轴（同时查询 store_beta 和 store_beta2 两个集合）
    默认只返回活动结束时间晚于今天的活动（未结束的活动）
    
    Args:
        platform: 平台名称，如 "tmall" 或 "天猫"
        store_name: 店铺名称，如 "liquora"
        event_name: 活动名称（精确匹配，可选）
        event_name_pattern: 活动名称模式（模糊匹配，支持正则表达式，可选）
                          例如："年中大促" 或 ".*大促.*" 用于正则匹配
        include_past_events: 是否包含已结束的活动（默认False，只返回活动结束时间晚于今天的活动）
    
    Returns:
        List[Dict]: 活动列表，每个活动包含：
            - event_name: 活动名称
            - event_start_date: 活动开始时间（store_beta）或 merchant_registration_start（store_beta2）
            - event_end_date: 活动结束时间（store_beta）或 merchant_registration_end（store_beta2）
            - warmup_start_date: 预热开始时间（如果有，仅 store_beta）
            - products: 商品列表（仅 store_beta2）
            - source: 数据来源（"store_beta" 或 "store_beta2"）
    
    注意：
        - 默认只返回活动结束时间晚于今天的活动（未结束的活动）
        - store_beta2 的规则：商家报名结束时间晚于今天的都能展示在时间轴上
        - 入参是今天的时间，与数据库里的活动结束时间对比
        - 活动结束时间晚于今天的全部输出
    """
    # 获取两个集合的 platform 配置
    import os
    from dotenv import load_dotenv
    load_dotenv(override=True)
    
    # store_beta 的 platform（从环境变量获取，默认为"天猫U先"）
    platform_beta = os.getenv("PLATFORM", "天猫U先")
    # store_beta2 的 platform（从环境变量获取，默认为"天猫"）
    platform_beta2 = os.getenv("PLATFORM_BETA2", "天猫")
    
    # 为了同时查询两个集合，我们总是分别使用它们对应的 platform 配置
    # 如果传入了 platform 参数，在结果中过滤匹配的活动
    query_platform_beta = platform_beta
    query_platform_beta2 = platform_beta2
    
    # 查询 store_beta 集合
    events_beta = query_events(
        platform=query_platform_beta,
        store_name=store_name,
        event_name=event_name,
        event_name_pattern=event_name_pattern,
        include_past_events=include_past_events
    )
    
    # 为 store_beta 的结果添加 source 标记
    for event in events_beta:
        event["source"] = "store_beta"
    
    # 查询 store_beta2 集合（使用专门的 platform）
    try:
        events_beta2 = query_events_from_beta2(
            platform=query_platform_beta2,
            store_name=store_name,
            include_past_events=include_past_events
        )
        
        # 如果指定了 event_name 或 event_name_pattern，进行过滤
        if event_name:
            events_beta2 = [e for e in events_beta2 if e.get("event_name") == event_name]
        elif event_name_pattern:
            import re
            pattern = re.compile(event_name_pattern, re.IGNORECASE)
            events_beta2 = [e for e in events_beta2 if pattern.search(e.get("event_name", ""))]
    except Exception as e:
        logger.warning(f"查询 store_beta2 集合失败: {e}")
        events_beta2 = []
    
    # 合并两个集合的结果
    all_events = events_beta + events_beta2
    
    # 如果传入了 platform 参数，过滤结果（但保留所有匹配的活动）
    # 注意：由于两个集合使用不同的 platform，这里我们不过滤，让所有活动都显示
    # 如果用户想要过滤，可以在 API 层面处理
    
    # 按开始时间排序
    all_events.sort(key=lambda x: (
        x.get("event_start_date") or 
        x.get("merchant_registration_start") or 
        datetime.min
    ))
    
    logger.info(f"合并查询结果: store_beta={len(events_beta)} (platform={query_platform_beta}), store_beta2={len(events_beta2)} (platform={query_platform_beta2}), 总计={len(all_events)}")
    
    return all_events


def get_today_event_timeline(
    platform: str = "tmall",
    store_name: str = "liquora",
    event_name: Optional[str] = None,
    event_name_pattern: Optional[str] = None
) -> str:
    """
    获取今天的活动时间轴文本
    默认只返回活动结束时间晚于今天的活动（未结束的活动）
    
    Args:
        platform: 平台名称
        store_name: 店铺名称
        event_name: 活动名称（精确匹配，可选）
        event_name_pattern: 活动名称模式（模糊匹配，支持正则表达式，可选）
    
    Returns:
        str: 格式化的时间轴文本
    """
    # 获取未结束的活动
    events = get_event_timeline(
        platform=platform,
        store_name=store_name,
        event_name=event_name,
        event_name_pattern=event_name_pattern,
        include_past_events=False
    )
    
    # 生成时间轴文本
    if not events:
        today = datetime.now().date()
        return f"📅 **活动时间轴**\n📆 日期: {today.strftime('%Y年%m月%d日')}\n\n暂无未结束的活动安排。"
    
    today = datetime.now().date()
    timeline_parts = ["📅 **活动时间轴**\n"]
    timeline_parts.append(f"📆 日期: {today.strftime('%Y年%m月%d日')}\n")
    
    # 按日期分组活动
    upcoming_events = []
    ongoing_events = []
    
    for event in events:
        source = event.get("source", "store_beta")
        
        # 根据数据源提取不同的字段
        if source == "store_beta2":
            # store_beta2 使用商家报名时间
            event_start = event.get("merchant_registration_start")
            event_end = event.get("merchant_registration_end")
            warmup_start = None  # store_beta2 没有预热期概念
        else:
            # store_beta 使用活动时间
            event_start = event.get("event_start_date")
            event_end = event.get("event_end_date")
            warmup_start = event.get("warmup_start_date")
        
        # 转换为 date 对象（处理时区问题）
        if event_start and isinstance(event_start, datetime):
            if event_start.tzinfo is not None:
                start_date = event_start.astimezone().date()
            else:
                start_date = event_start.date()
        elif event_start:
            start_date = event_start
        else:
            continue  # 跳过没有开始时间的活动
        
        if event_end and isinstance(event_end, datetime):
            if event_end.tzinfo is not None:
                end_date = event_end.astimezone().date()
            else:
                end_date = event_end.date()
        elif event_end:
            end_date = event_end
        else:
            continue  # 跳过没有结束时间的活动
        
        if warmup_start and isinstance(warmup_start, datetime):
            if warmup_start.tzinfo is not None:
                warmup_date = warmup_start.astimezone().date()
            else:
                warmup_date = warmup_start.date()
        elif warmup_start:
            warmup_date = warmup_start
        else:
            warmup_date = None
        
        # 判断活动状态（确保都是 date 对象）
        if isinstance(start_date, datetime):
            start_date = start_date.date()
        if isinstance(end_date, datetime):
            end_date = end_date.date()
        if isinstance(today, datetime):
            today = today.date()
        
        if start_date <= today <= end_date:
            ongoing_events.append((event, start_date, end_date, warmup_date))
        else:
            upcoming_events.append((event, start_date, end_date, warmup_date))
    
    # 生成进行中的活动
    if ongoing_events:
        timeline_parts.append("\n🔥 **进行中的活动**\n")
        for event, start_date, end_date, warmup_date in ongoing_events:
            event_name = event["event_name"]
            source = event.get("source", "store_beta")
            days_left = (end_date - today).days
            
            timeline_parts.append(f"• **{event_name}**")
            
            # 根据数据源显示不同的时间信息
            if source == "store_beta2":
                # store_beta2: 显示商家报名时间
                merchant_start = event.get("merchant_registration_start")
                merchant_end = event.get("merchant_registration_end")
                if merchant_start and merchant_end:
                    merchant_start_str = merchant_start.strftime('%Y-%m-%d %H:%M:%S') if isinstance(merchant_start, datetime) else str(merchant_start)
                    merchant_end_str = merchant_end.strftime('%Y-%m-%d %H:%M:%S') if isinstance(merchant_end, datetime) else str(merchant_end)
                    timeline_parts.append(f"  📍 商家报名时间: {merchant_start_str} 至 {merchant_end_str}")
                
                # 显示每个商品名称和商品报名时间
                products = event.get("products", [])
                if products:
                    timeline_parts.append(f"  📦 **商品信息:**")
                    for product in products:
                        product_name = product.get("product_name", "未知商品")
                        product_start = product.get("product_registration_start")
                        product_end = product.get("product_registration_end")
                        
                        timeline_parts.append(f"    • 商品名称: {product_name}")
                        if product_start and product_end:
                            product_start_str = product_start.strftime('%Y-%m-%d %H:%M:%S') if isinstance(product_start, datetime) else str(product_start)
                            product_end_str = product_end.strftime('%Y-%m-%d %H:%M:%S') if isinstance(product_end, datetime) else str(product_end)
                            timeline_parts.append(f"      商品报名时间: {product_start_str} 至 {product_end_str}")
            else:
                # store_beta: 显示活动期和预热期
                timeline_parts.append(f"  📍 活动期: {start_date.strftime('%Y-%m-%d')} 至 {end_date.strftime('%Y-%m-%d')}")
                if days_left >= 0:
                    timeline_parts.append(f"  ⏰ 剩余 {days_left} 天")
                if warmup_date:
                    timeline_parts.append(f"  🔥 预热期: {warmup_date.strftime('%Y-%m-%d')} 至 {start_date.strftime('%Y-%m-%d')}")
                
                # 添加商品信息（store_beta 格式）
                product_info = event.get("product_info")
                if product_info:
                    timeline_parts.append(f"  📦 **商品信息:**")
                    product_name = product_info.get("product_name", "")
                    if product_name:
                        timeline_parts.append(f"    • 商品名称: {product_name}")
                    product_id = product_info.get("product_id", "")
                    if product_id:
                        timeline_parts.append(f"    • 商品ID: {product_id}")
                    sales = product_info.get("sales")
                    if sales is not None:
                        timeline_parts.append(f"    • 销量: {sales}")
                    inventory = product_info.get("inventory", "")
                    if inventory:
                        timeline_parts.append(f"    • 库存: {inventory}")
                    purchase_limit = product_info.get("purchase_limit")
                    if purchase_limit is not None:
                        timeline_parts.append(f"    • 限购: {purchase_limit} 件")
                
                # 添加价格信息
                pricing = event.get("pricing")
                if pricing:
                    timeline_parts.append(f"  💰 **价格信息:**")
                    original_price = pricing.get("original_price")
                    campaign_price = pricing.get("campaign_price")
                    if original_price is not None:
                        timeline_parts.append(f"    • 原价: ¥{original_price}")
                    if campaign_price is not None:
                        timeline_parts.append(f"    • 活动价: ¥{campaign_price}")
                        if original_price is not None and campaign_price is not None:
                            discount = original_price - campaign_price
                            discount_rate = (discount / original_price * 100) if original_price > 0 else 0
                            timeline_parts.append(f"    • 优惠: ¥{discount} ({discount_rate:.1f}%)")
                
                # 添加材料状态
                materials = event.get("materials")
                if materials:
                    material_status = materials.get("material_status", "")
                    registration_status = materials.get("registration_status", "")
                    if material_status:
                        timeline_parts.append(f"  📋 材料状态: {material_status}")
                    if registration_status:
                        timeline_parts.append(f"  📝 报名状态: {registration_status}")
            
            timeline_parts.append("")
    
    # 生成即将开始的活动
    if upcoming_events:
        timeline_parts.append("\n📌 **即将开始的活动**\n")
        for event, start_date, end_date, warmup_date in upcoming_events:
            event_name = event["event_name"]
            source = event.get("source", "store_beta")
            days_until = (start_date - today).days
            
            timeline_parts.append(f"• **{event_name}**")
            
            # 根据数据源显示不同的时间信息
            if source == "store_beta2":
                # store_beta2: 显示商家报名时间
                merchant_start = event.get("merchant_registration_start")
                merchant_end = event.get("merchant_registration_end")
                if merchant_start and merchant_end:
                    merchant_start_str = merchant_start.strftime('%Y-%m-%d %H:%M:%S') if isinstance(merchant_start, datetime) else str(merchant_start)
                    merchant_end_str = merchant_end.strftime('%Y-%m-%d %H:%M:%S') if isinstance(merchant_end, datetime) else str(merchant_end)
                    timeline_parts.append(f"  📍 商家报名时间: {merchant_start_str} 至 {merchant_end_str}")
                    if days_until > 0:
                        timeline_parts.append(f"  ⏰ 还有 {days_until} 天开始")
                    elif days_until == 0:
                        timeline_parts.append(f"  ⏰ 今天开始！")
                
                # 显示每个商品名称和商品报名时间
                products = event.get("products", [])
                if products:
                    timeline_parts.append(f"  📦 **商品信息:**")
                    for product in products:
                        product_name = product.get("product_name", "未知商品")
                        product_start = product.get("product_registration_start")
                        product_end = product.get("product_registration_end")
                        
                        timeline_parts.append(f"    • 商品名称: {product_name}")
                        if product_start and product_end:
                            product_start_str = product_start.strftime('%Y-%m-%d %H:%M:%S') if isinstance(product_start, datetime) else str(product_start)
                            product_end_str = product_end.strftime('%Y-%m-%d %H:%M:%S') if isinstance(product_end, datetime) else str(product_end)
                            timeline_parts.append(f"      商品报名时间: {product_start_str} 至 {product_end_str}")
            else:
                # store_beta: 显示活动期和预热期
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
                
                # 添加商品信息（store_beta 格式）
                product_info = event.get("product_info")
                if product_info:
                    timeline_parts.append(f"  📦 **商品信息:**")
                    product_name = product_info.get("product_name", "")
                    if product_name:
                        timeline_parts.append(f"    • 商品名称: {product_name}")
                    product_id = product_info.get("product_id", "")
                    if product_id:
                        timeline_parts.append(f"    • 商品ID: {product_id}")
                    sales = product_info.get("sales")
                    if sales is not None:
                        timeline_parts.append(f"    • 销量: {sales}")
                    inventory = product_info.get("inventory", "")
                    if inventory:
                        timeline_parts.append(f"    • 库存: {inventory}")
                    purchase_limit = product_info.get("purchase_limit")
                    if purchase_limit is not None:
                        timeline_parts.append(f"    • 限购: {purchase_limit} 件")
                
                # 添加价格信息
                pricing = event.get("pricing")
                if pricing:
                    timeline_parts.append(f"  💰 **价格信息:**")
                    original_price = pricing.get("original_price")
                    campaign_price = pricing.get("campaign_price")
                    if original_price is not None:
                        timeline_parts.append(f"    • 原价: ¥{original_price}")
                    if campaign_price is not None:
                        timeline_parts.append(f"    • 活动价: ¥{campaign_price}")
                        if original_price is not None and campaign_price is not None:
                            discount = original_price - campaign_price
                            discount_rate = (discount / original_price * 100) if original_price > 0 else 0
                            timeline_parts.append(f"    • 优惠: ¥{discount} ({discount_rate:.1f}%)")
                
                # 添加材料状态
                materials = event.get("materials")
                if materials:
                    material_status = materials.get("material_status", "")
                    registration_status = materials.get("registration_status", "")
                    if material_status:
                        timeline_parts.append(f"  📋 材料状态: {material_status}")
                    if registration_status:
                        timeline_parts.append(f"  📝 报名状态: {registration_status}")
            
            timeline_parts.append("")
    
    return "\n".join(timeline_parts)


def check_event_status(
    platform: str = "tmall",
    store_name: str = "liquora",
    check_date: Optional[datetime] = None
) -> Dict[str, Any]:
    """
    检查指定日期的活动状态
    
    Args:
        platform: 平台名称
        store_name: 店铺名称
        check_date: 检查日期（默认为今天）
    
    Returns:
        Dict: 活动状态信息
    """
    if check_date is None:
        check_date = datetime.now()
    
    return query_event_by_date(platform, store_name, check_date)


if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv()
    
    # 测试1: 查询所有未结束的活动
    print("=" * 50)
    print("测试1: 查询所有未结束的活动")
    print("=" * 50)
    events = get_event_timeline(platform="tmall", store_name="liquora")
    print(f"✅ 找到 {len(events)} 个未结束的活动")
    for event in events[:5]:
        print(f"  - {event['event_name']}: {event['event_start_date']} 至 {event['event_end_date']}")
    
    # 测试2: 生成时间轴
    print("\n" + "=" * 50)
    print("测试2: 生成今日活动时间轴")
    print("=" * 50)
    timeline = get_today_event_timeline(platform="tmall", store_name="liquora")
    print(timeline)
    
    # 测试3: 检查今天的活动状态
    print("\n" + "=" * 50)
    print("测试3: 检查今天的活动状态")
    print("=" * 50)
    status = check_event_status(platform="tmall", store_name="liquora")
    print(f"✅ 活动状态: {status}")
