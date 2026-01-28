"""
活动时间轴查询示例
展示如何使用活动名称进行查询
"""
from event_timeline_utils import get_all_events, get_today_timeline
from dotenv import load_dotenv

load_dotenv()

# 示例1: 查询所有活动
print("=" * 50)
print("示例1: 查询所有活动")
print("=" * 50)
all_events = get_all_events(platform="tmall", store_name="loewe")
print(f"找到 {len(all_events)} 个活动")
for event in all_events[:5]:  # 只显示前5个
    print(f"  - {event['event_name']}: {event['event_start_date']} 至 {event['event_end_date']}")

# 示例2: 按活动名称精确匹配
print("\n" + "=" * 50)
print("示例2: 按活动名称精确匹配（例如：年中大促）")
print("=" * 50)
specific_event = get_all_events(
    platform="tmall",
    store_name="loewe",
    event_name="年中大促"  # 精确匹配
)
print(f"找到 {len(specific_event)} 个匹配的活动")
for event in specific_event:
    print(f"  - {event['event_name']}: {event['event_start_date']} 至 {event['event_end_date']}")

# 示例3: 按活动名称模糊匹配（正则表达式）
print("\n" + "=" * 50)
print("示例3: 按活动名称模糊匹配（包含'大促'的活动）")
print("=" * 50)
promotion_events = get_all_events(
    platform="tmall",
    store_name="loewe",
    event_name_pattern=".*大促.*"  # 模糊匹配，包含"大促"
)
print(f"找到 {len(promotion_events)} 个匹配的活动")
for event in promotion_events:
    print(f"  - {event['event_name']}: {event['event_start_date']} 至 {event['event_end_date']}")

# 示例4: 生成特定活动的时间轴
print("\n" + "=" * 50)
print("示例4: 生成特定活动的时间轴（精确匹配）")
print("=" * 50)
timeline = get_today_timeline(
    platform="tmall",
    store_name="loewe",
    event_name="年中大促"  # 只显示"年中大促"的时间轴
)
print(timeline)

# 示例5: 生成包含特定关键词的活动时间轴
print("\n" + "=" * 50)
print("示例5: 生成包含'大促'的活动时间轴（模糊匹配）")
print("=" * 50)
timeline_pattern = get_today_timeline(
    platform="tmall",
    store_name="loewe",
    event_name_pattern=".*大促.*"  # 显示所有包含"大促"的活动
)
print(timeline_pattern)

# 示例6: 结合日期范围查询
print("\n" + "=" * 50)
print("示例6: 查询未来30天内的活动")
print("=" * 50)
from datetime import datetime, timedelta
today = datetime.now()
future_events = get_all_events(
    platform="tmall",
    store_name="loewe",
    start_date=today,
    end_date=today + timedelta(days=30)
)
print(f"找到 {len(future_events)} 个未来30天内的活动")
for event in future_events:
    print(f"  - {event['event_name']}: {event['event_start_date']} 至 {event['event_end_date']}")

