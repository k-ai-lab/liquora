"""
活动时间轴定时任务
每天自动生成并发送活动时间轴
注意：此文件需要根据你的实际架构调整导入路径
"""
import os
import sys
import logging
from datetime import datetime
from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger
from dotenv import load_dotenv

# 导入时间轴发送工具（根据你的架构调整路径）
from send_timeline import send_timeline_to_session

# 注意：以下导入需要根据你的实际架构调整
# 如果数据库工具在不同的位置，请修改导入路径
# sys.path.append('path/to/your/db/utils')
# from utils.db import get_sessions_collection

load_dotenv()

logger = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)


def get_default_chat_session(get_sessions_collection_func=None) -> tuple:
    """
    获取默认的聊天会话ID和用户ID
    可以从数据库或配置中获取
    
    Args:
        get_sessions_collection_func: 获取会话集合的函数
    
    Returns:
        tuple: (chat_session_id, user_id)
    """
    # 方式1: 从环境变量获取
    session_id = os.getenv("DEFAULT_CHAT_SESSION_ID")
    user_id = os.getenv("DEFAULT_USER_ID")
    
    if session_id and user_id:
        return session_id, user_id
    
    # 方式2: 从数据库获取最新的会话
    if get_sessions_collection_func:
        try:
            sessions_col = get_sessions_collection_func()
            latest_session = sessions_col.find_one(
                {},
                sort=[("created_at", -1)]
            )
            if latest_session:
                return latest_session.get("session_id"), latest_session.get("user_id")
        except Exception as e:
            logger.warning(f"无法从数据库获取会话: {str(e)}")
    
    # 方式3: 使用默认值（需要根据实际情况修改）
    return "daily_timeline_session", "system_user"


def send_daily_timeline(get_sessions_collection_func=None):
    """
    每天发送活动时间轴的任务函数
    
    Args:
        get_sessions_collection_func: 获取会话集合的函数
    """
    try:
        logger.info("开始执行每日活动时间轴发送任务...")
        
        # 获取会话信息
        chat_session_id, user_id = get_default_chat_session(get_sessions_collection_func)
        logger.info(f"使用会话ID: {chat_session_id}, 用户ID: {user_id}")
        
        # 从环境变量获取活动名称过滤（可选）
        event_name = os.getenv("DEFAULT_EVENT_NAME")  # 精确匹配
        event_name_pattern = os.getenv("DEFAULT_EVENT_NAME_PATTERN")  # 模糊匹配（正则）
        
        # 发送时间轴
        success = send_timeline_to_session(
            chat_session_id=chat_session_id,
            user_id=user_id,
            platform=os.getenv("DEFAULT_PLATFORM", "tmall"),
            store_name=os.getenv("DEFAULT_STORE_NAME", "loewe"),
            event_name=event_name,
            event_name_pattern=event_name_pattern,
            get_sessions_collection_func=get_sessions_collection_func
        )
        
        if success:
            logger.info("每日活动时间轴发送成功")
        else:
            logger.error("每日活动时间轴发送失败")
            
    except Exception as e:
        logger.error(f"执行每日时间轴任务时出错: {str(e)}")
        import traceback
        logger.error(traceback.format_exc())


def start_scheduler(
    hour: int = 9,
    minute: int = 0,
    timezone: str = "Asia/Shanghai",
    get_sessions_collection_func=None
):
    """
    启动定时任务调度器
    
    Args:
        hour: 每天执行的小时（0-23）
        minute: 每天执行的分钟（0-59）
        timezone: 时区
        get_sessions_collection_func: 获取会话集合的函数
    """
    scheduler = BlockingScheduler(timezone=timezone)
    
    # 添加每日任务（使用 lambda 传递函数）
    scheduler.add_job(
        lambda: send_daily_timeline(get_sessions_collection_func),
        trigger=CronTrigger(hour=hour, minute=minute),
        id='daily_event_timeline',
        name='每日活动时间轴',
        replace_existing=True
    )
    
    logger.info(f"定时任务已启动，将在每天 {hour:02d}:{minute:02d} 执行")
    
    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        logger.info("定时任务已停止")
        scheduler.shutdown()


if __name__ == "__main__":
    # 从环境变量获取执行时间，默认为每天9:00
    hour = int(os.getenv("TIMELINE_SCHEDULE_HOUR", "9"))
    minute = int(os.getenv("TIMELINE_SCHEDULE_MINUTE", "0"))
    timezone = os.getenv("TIMELINE_TIMEZONE", "Asia/Shanghai")
    
    # 示例：如果数据库工具在 kaytune-agent-server 中
    # sys.path.append('kaytune-agent/kaytune-agent-server')
    # from utils.db import get_sessions_collection
    # get_sessions_collection_func = get_sessions_collection
    # 否则设置为 None，使用环境变量中的会话ID
    get_sessions_collection_func = None
    
    # 启动调度器
    start_scheduler(
        hour=hour,
        minute=minute,
        timezone=timezone,
        get_sessions_collection_func=get_sessions_collection_func
    )

