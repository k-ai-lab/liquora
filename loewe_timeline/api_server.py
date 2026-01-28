#!/usr/bin/env python3
"""
Liquora REST API 服务器
提供标准的 REST API 接口，替代 MCP 协议
"""
import os
import logging
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from typing import Optional, List, Dict, Any
from datetime import datetime
from dotenv import load_dotenv
# 支持直接运行和作为包导入
try:
    from .query import get_event_timeline, get_today_event_timeline, check_event_status
except ImportError:
    # 直接运行时使用绝对导入
    from query import get_event_timeline, get_today_event_timeline, check_event_status

# 加载环境变量
load_dotenv()

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# 创建 FastAPI 应用
app = FastAPI(
    title="Liquora 活动时间轴 API",
    description="提供活动时间轴查询的 REST API 接口",
    version="1.0.0"
)

# 配置 CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 生产环境应该限制具体域名
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def root():
    """API 根路径"""
    return {
        "name": "Liquora 活动时间轴 API",
        "version": "1.0.0",
        "endpoints": {
            "GET /api/events": "查询活动列表",
            "GET /api/timeline": "获取今日时间轴",
            "GET /api/status": "检查活动状态",
            "GET /api/health": "健康检查"
        }
    }


@app.get("/api/health")
async def health_check():
    """健康检查"""
    try:
        # 测试数据库连接
        try:
            from .db import get_mongo_client
        except ImportError:
            from db import get_mongo_client
        client = get_mongo_client()
        client.admin.command('ping')
        return {
            "status": "healthy",
            "database": "connected",
            "timestamp": datetime.now().isoformat()
        }
    except Exception as e:
        logger.error(f"健康检查失败: {e}")
        raise HTTPException(status_code=503, detail=f"服务不可用: {str(e)}")


@app.get("/api/events")
async def get_events(
    platform: Optional[str] = Query(None, description="平台名称，如 'tmall' 或 '天猫U先'"),
    store_name: Optional[str] = Query(None, description="店铺名称，如 'liquora'"),
    event_name: Optional[str] = Query(None, description="活动名称（精确匹配）"),
    event_name_pattern: Optional[str] = Query(None, description="活动名称模式（正则表达式）"),
    include_past_events: bool = Query(False, description="是否包含已结束的活动")
):
    """
    查询活动列表
    
    返回 JSON 格式的活动列表
    """
    try:
        events = get_event_timeline(
            platform=platform or "",
            store_name=store_name or "",
            event_name=event_name,
            event_name_pattern=event_name_pattern,
            include_past_events=include_past_events
        )
        
        # 格式化日期为字符串
        formatted_events = []
        for event in events:
            source = event.get("source", "store_beta")
            
            if source == "store_beta2":
                # store_beta2 格式
                formatted_event = {
                    "event_name": event.get("event_name", ""),
                    "source": "store_beta2",
                    "merchant_registration_start": event.get("merchant_registration_start").isoformat() if isinstance(event.get("merchant_registration_start"), datetime) else (str(event.get("merchant_registration_start")) if event.get("merchant_registration_start") else None),
                    "merchant_registration_end": event.get("merchant_registration_end").isoformat() if isinstance(event.get("merchant_registration_end"), datetime) else (str(event.get("merchant_registration_end")) if event.get("merchant_registration_end") else None),
                    "products": []
                }
                
                # 格式化商品信息
                products = event.get("products", [])
                for product in products:
                    formatted_product = {
                        "product_name": product.get("product_name", ""),
                        "product_registration_start": product.get("product_registration_start").isoformat() if isinstance(product.get("product_registration_start"), datetime) else (str(product.get("product_registration_start")) if product.get("product_registration_start") else None),
                        "product_registration_end": product.get("product_registration_end").isoformat() if isinstance(product.get("product_registration_end"), datetime) else (str(product.get("product_registration_end")) if product.get("product_registration_end") else None),
                        "phase_name": product.get("phase_name", "")
                    }
                    formatted_event["products"].append(formatted_product)
                
                # 添加其他字段
                if "platform" in event:
                    formatted_event["platform"] = event.get("platform")
                if "calendar_type" in event:
                    formatted_event["calendar_type"] = event.get("calendar_type")
                if "campaign_year" in event:
                    formatted_event["campaign_year"] = event.get("campaign_year")
            else:
                # store_beta 格式
                formatted_event = {
                    "event_name": event.get("event_name", ""),
                    "source": "store_beta",
                    "event_start_date": event.get("event_start_date").isoformat() if isinstance(event.get("event_start_date"), datetime) else str(event.get("event_start_date", "")),
                    "event_end_date": event.get("event_end_date").isoformat() if isinstance(event.get("event_end_date"), datetime) else str(event.get("event_end_date", "")),
                    "warmup_start_date": event.get("warmup_start_date").isoformat() if isinstance(event.get("warmup_start_date"), datetime) and event.get("warmup_start_date") else (str(event.get("warmup_start_date")) if event.get("warmup_start_date") else None)
                }
                
                # 添加商品信息（如果存在）
                if "product_info" in event:
                    formatted_event["product_info"] = event.get("product_info")
                
                # 添加价格信息（如果存在）
                if "pricing" in event:
                    formatted_event["pricing"] = event.get("pricing")
                
                # 添加材料状态（如果存在）
                if "materials" in event:
                    formatted_event["materials"] = event.get("materials")
            
            formatted_events.append(formatted_event)
        
        return {
            "success": True,
            "count": len(formatted_events),
            "events": formatted_events
        }
        
    except Exception as e:
        logger.error(f"查询活动失败: {e}")
        raise HTTPException(status_code=500, detail=f"查询活动失败: {str(e)}")


@app.get("/api/timeline")
async def get_timeline(
    platform: Optional[str] = Query(None, description="平台名称"),
    store_name: Optional[str] = Query(None, description="店铺名称"),
    event_name: Optional[str] = Query(None, description="活动名称（精确匹配）"),
    event_name_pattern: Optional[str] = Query(None, description="活动名称模式（正则表达式）"),
    format: str = Query("text", description="返回格式: 'text' (Markdown) 或 'json' (结构化数据)")
):
    """
    获取今日活动时间轴
    
    返回格式化的时间轴文本或 JSON 数据
    """
    try:
        timeline_text = get_today_event_timeline(
            platform=platform or "",
            store_name=store_name or "",
            event_name=event_name,
            event_name_pattern=event_name_pattern
        )
        
        if format == "json":
            # 返回结构化数据
            events = get_event_timeline(
                platform=platform or "",
                store_name=store_name or "",
                event_name=event_name,
                event_name_pattern=event_name_pattern,
                include_past_events=False
            )
            return {
                "success": True,
                "timeline_text": timeline_text,
                "events": events
            }
        else:
            # 返回文本格式
            return {
                "success": True,
                "timeline": timeline_text,
                "format": "markdown"
            }
        
    except Exception as e:
        logger.error(f"获取时间轴失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取时间轴失败: {str(e)}")


@app.get("/api/status")
async def check_status(
    platform: Optional[str] = Query(None, description="平台名称"),
    store_name: Optional[str] = Query(None, description="店铺名称"),
    date: Optional[str] = Query(None, description="日期字符串，格式 'YYYY-MM-DD'（默认为今天）")
):
    """
    检查指定日期的活动状态
    """
    try:
        # 解析日期
        if date:
            check_date = datetime.strptime(date, "%Y-%m-%d")
        else:
            check_date = None
        
        # 检查活动状态
        status = check_event_status(
            platform=platform or "",
            store_name=store_name or "",
            check_date=check_date
        )
        
        # 格式化日期
        if status.get("event"):
            event = status["event"]
            if "event_start_date" in event and isinstance(event["event_start_date"], datetime):
                event["event_start_date"] = event["event_start_date"].isoformat()
            if "event_end_date" in event and isinstance(event["event_end_date"], datetime):
                event["event_end_date"] = event["event_end_date"].isoformat()
            if "warmup_start_date" in event and event["warmup_start_date"] and isinstance(event["warmup_start_date"], datetime):
                event["warmup_start_date"] = event["warmup_start_date"].isoformat()
        
        return {
            "success": True,
            "check_date": date if date else datetime.now().strftime("%Y-%m-%d"),
            "status": status
        }
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=f"日期格式错误: {str(e)}")
    except Exception as e:
        logger.error(f"检查活动状态失败: {e}")
        raise HTTPException(status_code=500, detail=f"检查活动状态失败: {str(e)}")


if __name__ == "__main__":
    import uvicorn
    
    port = int(os.getenv("API_PORT", "8020"))
    host = os.getenv("API_HOST", "0.0.0.0")
    
    print("=" * 60)
    print("🚀 Liquora REST API 服务器")
    print("=" * 60)
    print(f"📡 服务器地址: http://{host}:{port}")
    print(f"📚 API 文档: http://{host}:{port}/docs")
    print(f"📋 健康检查: http://{host}:{port}/api/health")
    print("\n📋 可用接口:")
    print("  • GET  /api/events - 查询活动列表")
    print("  • GET  /api/timeline - 获取今日时间轴")
    print("  • GET  /api/status - 检查活动状态")
    print("  • GET  /api/health - 健康检查")
    print("\n💡 按 Ctrl+C 停止服务器")
    print("=" * 60 + "\n")
    
    uvicorn.run(app, host=host, port=port)
