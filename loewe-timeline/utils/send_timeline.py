"""
通过聊天接口发送活动时间轴
注意：此文件需要根据你的实际架构调整导入路径
"""
import os
import sys
import logging
import uuid
from datetime import datetime
from typing import Optional
from dotenv import load_dotenv

# 导入时间轴生成工具（根据你的架构调整路径）
from event_timeline_utils import get_today_timeline

# 注意：以下导入需要根据你的实际架构调整
# 如果数据库工具在不同的位置，请修改导入路径
# sys.path.append('path/to/your/db/utils')
# from utils.db import get_sessions_collection

load_dotenv()

logger = logging.getLogger(__name__)


def send_timeline_to_session_db(
    timeline_text: str,
    chat_session_id: str,
    user_id: str,
    get_sessions_collection_func=None  # 传入数据库函数
) -> bool:
    """
    直接将时间轴消息添加到聊天会话的数据库中
    
    Args:
        timeline_text: 时间轴文本内容
        chat_session_id: 聊天会话ID
        user_id: 用户ID
        get_sessions_collection_func: 获取会话集合的函数（需要根据你的架构传入）
    
    Returns:
        bool: 是否发送成功
    """
    if not get_sessions_collection_func:
        logger.error("需要提供 get_sessions_collection_func 函数")
        return False
    
    try:
        sessions_col = get_sessions_collection_func()
        
        # 创建系统消息（作为助手消息）
        message_id = str(uuid.uuid4())
        system_message = {
            "role": "assistant",
            "type": "",
            "content": [{"type": "answer", "content": timeline_text}],
            "user_rating": 0,
            "user_liked": None,
            "user_comment": "",
            "timestamp": datetime.now().isoformat(),
            "message_id": message_id
        }
        
        # 更新会话，添加消息
        result = sessions_col.update_one(
            {"session_id": chat_session_id},
            {
                "$push": {"messages": system_message},
                "$set": {
                    "updated_at": datetime.now(),
                    "last_message_at": datetime.now()
                }
            }
        )
        
        if result.modified_count > 0:
            logger.info(f"时间轴已添加到会话 {chat_session_id}")
            return True
        else:
            # 如果会话不存在，创建新会话
            logger.warning(f"会话 {chat_session_id} 不存在，尝试创建...")
            new_session = {
                "session_id": chat_session_id,
                "user_id": user_id,
                "title": "每日活动时间轴",
                "tags": ["系统消息", "活动时间轴"],
                "messages": [system_message],
                "created_at": datetime.now(),
                "updated_at": datetime.now(),
                "last_message_at": datetime.now(),
                "is_collected": False
            }
            sessions_col.insert_one(new_session)
            logger.info(f"已创建新会话 {chat_session_id} 并添加时间轴")
            return True
            
    except Exception as e:
        logger.error(f"添加时间轴到数据库失败: {str(e)}")
        import traceback
        logger.error(traceback.format_exc())
        return False


def send_timeline_to_session(
    chat_session_id: str,
    user_id: str,
    platform: str = "tmall",
    store_name: str = "loewe",
    event_name: Optional[str] = None,
    event_name_pattern: Optional[str] = None,
    include_past_events: bool = False,
    get_sessions_collection_func=None
) -> bool:
    """
    生成并发送今天的活动时间轴到指定会话
    
    Args:
        chat_session_id: 聊天会话ID
        user_id: 用户ID
        platform: 平台名称
        store_name: 店铺名称
        event_name: 活动名称（精确匹配，可选）。如果提供，只返回该活动的时间轴
        event_name_pattern: 活动名称模式（模糊匹配，支持正则表达式，可选）
                          例如："年中大促" 或 ".*大促.*" 用于正则匹配
        include_past_events: 是否包含已结束的活动（默认False，只返回活动结束时间晚于今天的活动）
        get_sessions_collection_func: 获取会话集合的函数
    
    Returns:
        bool: 是否发送成功
    
    示例:
        # 发送所有活动的时间轴
        send_timeline_to_session(chat_session_id="xxx", user_id="yyy")
        
        # 只发送"年中大促"的时间轴
        send_timeline_to_session(chat_session_id="xxx", user_id="yyy", event_name="年中大促")
        
        # 发送包含"大促"的所有活动时间轴
        send_timeline_to_session(chat_session_id="xxx", user_id="yyy", event_name_pattern=".*大促.*")
    """
    try:
        # 生成时间轴（默认只返回活动结束时间晚于今天的活动）
        timeline_text = get_today_timeline(
            platform=platform,
            store_name=store_name,
            event_name=event_name,
            event_name_pattern=event_name_pattern,
            include_past_events=include_past_events
        )
        
        # 直接添加到数据库
        return send_timeline_to_session_db(
            timeline_text=timeline_text,
            chat_session_id=chat_session_id,
            user_id=user_id,
            get_sessions_collection_func=get_sessions_collection_func
        )
    except Exception as e:
        logger.error(f"生成并发送时间轴失败: {str(e)}")
        import traceback
        logger.error(traceback.format_exc())
        return False


if __name__ == "__main__":
    # 测试（需要根据你的架构调整）
    from dotenv import load_dotenv
    load_dotenv()
    
    # 示例：如果数据库工具在 kaytune-agent-server 中
    # sys.path.append('kaytune-agent/kaytune-agent-server')
    # from utils.db import get_sessions_collection
    
    # 需要提供真实的 chat_session_id 和 user_id
    test_session_id = "test_session_123"
    test_user_id = "test_user_123"
    
    # success = send_timeline_to_session(
    #     chat_session_id=test_session_id,
    #     user_id=test_user_id,
    #     get_sessions_collection_func=get_sessions_collection
    # )
    # print(f"发送结果: {'成功' if success else '失败'}")

