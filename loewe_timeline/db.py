"""
Liquora 数据库连接管理模块
提供 MongoDB 连接的单例模式管理
"""
import os
import logging
from pymongo import MongoClient
from pymongo.errors import ConnectionFailure, ServerSelectionTimeoutError
from dotenv import load_dotenv

load_dotenv(override=True)

# 单例模式，避免重复创建连接
_client = None

logger = logging.getLogger(__name__)

# MongoDB 配置（从环境变量获取）
MONGODB_USERNAME = os.getenv('INFO_DEPT_USERNAME')
MONGODB_PASSWORD = os.getenv('INFO_DEPT_PASSWORD')
MONGODB_HOST = os.getenv('MONGODB_HOST')
MONGODB_PORT = os.getenv('MONGODB_PORT')
MONGODB_DATABASE = os.getenv('MONGODB_DATABASE')
MONGODB_AUTH_SOURCE = os.getenv('MONGODB_AUTH_SOURCE')
MONGODB_COLLECTION_EVENT = os.getenv('MONGODB_COLLECTION_EVENT', 'store_beta')
MONGODB_COLLECTION_EVENT2 = os.getenv('MONGODB_COLLECTION_EVENT2', 'store_beta2')


def get_mongo_client():
    """
    获取 MongoDB 客户端实例（单例模式）
    
    Returns:
        MongoClient: MongoDB 客户端实例
        
    Raises:
        ConnectionError: 如果连接失败
    """
    global _client
    if _client is None:
        if not MONGODB_USERNAME or not MONGODB_PASSWORD:
            raise ValueError("MongoDB credentials not found in environment variables. Please set INFO_DEPT_USERNAME and INFO_DEPT_PASSWORD in .env file.")
        
        mongo_uri = f"mongodb://{MONGODB_USERNAME}:{MONGODB_PASSWORD}@{MONGODB_HOST}:{MONGODB_PORT}/{MONGODB_DATABASE}?authSource={MONGODB_AUTH_SOURCE}"
        _client = MongoClient(
            mongo_uri,
            serverSelectionTimeoutMS=5000,
            connectTimeoutMS=5000,
            socketTimeoutMS=5000,
        )
    
    # 测试连接
    try:
        _client.admin.command('ping')
        logger.info("MongoDB连接成功")
    except (ConnectionFailure, ServerSelectionTimeoutError) as e:
        logger.error(f"MongoDB连接失败: {e}")
        raise ConnectionError("数据库连接超时，请检查网络连接或联系管理员")
    except Exception as e:
        logger.error(f"MongoDB连接异常: {e}")
        raise ConnectionError("数据库连接异常")
    
    return _client


def get_database():
    """
    获取数据库实例
    
    Returns:
        Database: MongoDB 数据库实例
    """
    client = get_mongo_client()
    return client[MONGODB_DATABASE]


def get_event_collection():
    """
    获取事件集合（store_beta）
    
    Returns:
        Collection: 事件集合实例
    """
    db = get_database()
    return db[MONGODB_COLLECTION_EVENT]


def get_event_collection2():
    """
    获取事件集合2（store_beta2）
    
    Returns:
        Collection: 事件集合2实例
    """
    db = get_database()
    return db[MONGODB_COLLECTION_EVENT2]


if __name__ == '__main__':
    # 测试连接
    try:
        client = get_mongo_client()
        print("✅ MongoDB 连接成功")
        
        db = get_database()
        print(f"✅ 数据库: {db.name}")
        
        collection = get_event_collection()
        print(f"✅ 事件集合: {collection.name}")
        
        # 测试查询
        count = collection.count_documents({})
        print(f"✅ 事件总数: {count}")
        
    except Exception as e:
        print(f"❌ 连接失败: {e}")
