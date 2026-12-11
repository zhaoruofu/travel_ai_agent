import os
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage

# 1. 把当前目录 .env 文件里的环境变量加载进内存
load_dotenv()


# 2. 初始化大模型客户端（所有 LangChain/LangGraph 项目的起点）
llm = ChatOpenAI(
    model=os.getenv("MODEL_NAME", "deepseek-chat"),
    api_key=os.getenv("OPENAI_API_KEY"),
    base_url=os.getenv("OPENAI_BASE_URL"),
    temperature=0.7  # 0~1之间：越低越严谨稳定，越高越有创意
)

# 3. 封装一个最简单的规划函数
def plan_trip(destination: str, days: int, budget: str) -> str:
    messages = [
         # SystemMessage 用来“立人设”和定规矩
         SystemMessage(content="你是一个专业的旅游规划师，擅长根据用户需求制定详细的旅游计划。"),
         # HumanMessage uses to make the next message
         HumanMessage(content=f"请为我规划去[{destination}]玩[{days}]天,预算[{budget}]的行程")
    ]
    response = llm.invoke(messages)
    return response.content


if __name__ == "__main__":
    print(f"正在思考行程，，，，，\n")
    result = plan_trip(destination="北京", days=3, budget="5000")
    print(result)
