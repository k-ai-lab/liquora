"""
快速开始模板：使用 uv + Qwen Agent + FastAPI

1. 创建项目: uv init
2. 添加依赖到 pyproject.toml:
   - fastapi
   - uvicorn
   - qwen-agent
   - python-dotenv
3. 安装: uv sync
4. 运行: uv run python main.py
"""

from fastapi import FastAPI
from qwen_agent.agents import Assistant
from dotenv import load_dotenv
import os

load_dotenv()

app = FastAPI()

# 初始化 Qwen Agent
llm_config = {
    'model': 'qwen-plus',  # 或 'qwen-max', 'qwen-turbo'
    'model_server': 'dashscope',
    'generate_cfg': {'temperature': 0.6}
}

assistant = Assistant(
    llm=llm_config,
    name="助手",
    system_message="你是一个有用的AI助手。"
)

@app.post("/chat")
async def chat(query: str):
    """简单的聊天接口"""
    messages = [{"role": "user", "content": query}]
    
    response_text = ''
    for batch in assistant.run(messages=messages):
        if isinstance(batch, dict):
            response_text += batch.get('content', '')
        elif isinstance(batch, str):
            response_text += batch
    
    return {"response": response_text}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

