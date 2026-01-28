"""
测试活动时间轴功能
验证：只返回活动结束时间晚于今天的活动
"""
from event_timeline_utils import get_all_events, get_today_timeline
from datetime import datetime, timedelta
from dotenv import load_dotenv

load_dotenv()

print("=" * 60)
print("测试：活动结束时间晚于今天的活动查询")
print("=" * 60)

# 获取今天的日期
today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
print(f"\n今天的日期: {today.strftime('%Y-%m-%d')}\n")

# 测试1: 默认查询（只返回未结束的活动）
print("测试1: 默认查询（只返回活动结束时间晚于今天的活动）")
print("-" * 60)
events = get_all_events(platform="tmall", store_name="loewe")
print(f"找到 {len(events)} 个未结束的活动")
for event in events[:5]:  # 只显示前5个
    end_date = event['event_end_date']
    if isinstance(end_date, datetime):
        end_date_str = end_date.strftime('%Y-%m-%d')
        end_date_date = end_date.date()
    else:
        end_date_str = str(end_date)
        end_date_date = end_date
    today_date = today.date()
    status = "✅ 未结束" if end_date_date > today_date else "❌ 已结束"
    print(f"  - {event['event_name']}: 结束日期 {end_date_str} {status}")

# 测试2: 包含已结束的活动
print("\n测试2: 包含已结束的活动（include_past_events=True）")
print("-" * 60)
all_events = get_all_events(platform="tmall", store_name="loewe", include_past_events=True)
print(f"找到 {len(all_events)} 个活动（包括已结束的）")

# 统计
ongoing_count = 0
past_count = 0
for event in all_events:
    end_date = event['event_end_date']
    if isinstance(end_date, datetime):
        end_date_date = end_date.date()
    else:
        end_date_date = end_date
    today_date = today.date()
    if end_date_date > today_date:
        ongoing_count += 1
    else:
        past_count += 1

print(f"  - 未结束的活动: {ongoing_count} 个")
print(f"  - 已结束的活动: {past_count} 个")

# 测试3: 生成时间轴（默认只显示未结束的活动）
print("\n测试3: 生成时间轴（默认只显示未结束的活动）")
print("-" * 60)
timeline = get_today_timeline(platform="tmall", store_name="loewe")
print(timeline)

# 测试4: 验证查询逻辑
print("\n测试4: 验证查询逻辑")
print("-" * 60)
print("验证：所有返回的活动，其结束日期都应该晚于今天")
all_valid = True
for event in events:
    end_date = event['event_end_date']
    if isinstance(end_date, datetime):
        end_date_date = end_date.date()
    else:
        end_date_date = end_date
    today_date = today.date()
    if end_date_date <= today_date:
        print(f"  ❌ 错误：活动 '{event['event_name']}' 的结束日期 {end_date_date} 不晚于今天 {today_date}")
        all_valid = False

if all_valid:
    print(f"  ✅ 验证通过：所有 {len(events)} 个活动的结束日期都晚于今天")

print("\n" + "=" * 60)
print("测试完成")
print("=" * 60)

