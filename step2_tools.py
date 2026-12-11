import os
import requests
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langchain_core.tools import tool
from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from db import get_cached_weather, set_cached_weather


load_dotenv()


# 常用城市ID映射（避开之前 geo/v2 的 403 权限问题）
CITY_IDS = {
    "北京": "101010100",
    "上海": "101020100",
    "杭州": "101210101",
    "成都": "101270101",
    "广州": "101280101",
    "深圳": "101280601",
}


# 1. 定义工具：注意！函数的注释（docstring）和参数类型提示非常重要
#    大模型看不到函数内部代码，它全靠读这行说明来决定“什么时候用、怎么传参”
@tool
def get_weather(city: str) -> str:
    """query the weather forecast for the next 3 days for a specified city in China,
    the parameter city is the Chinese name of the city, e.g. '北京', '上海', '杭州'"""
    city_id = CITY_IDS.get(city)
    api_key = os.getenv("QWEATHER_API_KEY", "")
    api_base = os.getenv("QWEATHER_API_BASE", "").strip()

    """查询指定中国城市的未来3天天气预报。参数 city 为中文城市名，例如 '杭州' 或 '北京'。"""
    # 1. 先查 Redis 缓存！
    cached = get_cached_weather(city)
    if cached:
        print(f"[Redis 缓存命中] 直接返回{city} 天气")
        return cached

    if city_id and api_key and api_base:
        if not api_base.startswith(("http://","https://")):
            api_base = f"https://{api_base}"
        if not api_base.endswith("/"):
            api_base += "/"
        try:
            resp = requests.get(
                f"{api_base}v7/weather/3d",
                params={"location": city_id, "lang": "zh"},
                headers={"X-QW-Api-key": api_key},
                timeout=10,
            )
            data = resp.json()
            if data.get("code") == "200":
                lines = []
                for d in data.get("daily", []):
                    lines.append(
                        f"{d['fxDate']}:白天{d['textDay']}/夜间{d['textNight']},"
                        f"{d['tempMin']}~{d['tempMax']}°C, {d['windDirDay']}{d['windScaleDay']}级"
                    )
                weather_text = f"{city}未来3天天气预报:\n" + "\n".join(lines)
                set_cached_weather(city, weather_text)  # 2. 查完存进 Redis 缓存3小时！
                return weather_text
            else:
                return f"获取天气失败: {resp.status_code} {data}"
        except Exception as e:
            return f"获取天气失败: {e}"
        

    return f"暂未进到{city}的实时天气，请按当季常规气候给出建议。"

# 2. 初始化模型，并把工具“绑定”到模型上
llm = ChatOpenAI(
    model=os.getenv("OPENAI_MODEL", "deepseek-chat"),
    api_key=os.getenv("OPENAI_API_KEY"),
    base_url=os.getenv("OPENAI_BASE_URL"),
    temperature=0.3,
)
llm_with_tools = llm.bind_tools([get_weather])

# 3. 工具调用的“标准两回合对话”
def ask_weather_assistant(question: str) -> str:
    massages = [
        SystemMessage(content="你是旅行天气顾问，涉及具体城市天气时，必须先调用 get_weather 工具查询天气信息后再回答。"),
        HumanMessage(content=question),
    ]
    
    # 【第1回合】问大模型：大模型不会直接编答案，而是返回一个带 tool_calls 指令的消息
    ai_msg = llm_with_tools.invoke(massages)
    massages.append(ai_msg)


    # 判断大模型是不是申请调工具了
    if ai_msg.tool_calls:
        print("大模型决定调用工具",ai_msg.tool_calls)
        for tool_call in ai_msg.tool_calls:
            if tool_call["name"] == "get_weather":
                # use the program python to call the tool
                tool_output = get_weather.invoke(tool_call["args"])
                print("工具返回结果:\n" + tool_output + "\n")

                # 把工具结果包装成 ToolMessage（必须带上对应的 tool_call_id）塞回对话
                massages.append(
                ToolMessage(content=tool_output, tool_call_id=tool_call["id"])
            )


        # 【第2回合】把真实天气喂给大模型，让它结合数据写出最终人话
        final_msg = llm_with_tools.invoke(massages)
        return final_msg.content

    return ai_msg.content

if __name__ == "__main__":
    print("the first stet: detect the self of the tool(built a good habits:detect the tools first and then call AI)")
    print(get_weather.invoke({"city": "北京"}))
    print("-" * 50)


    print("the second stet: call the AI with the tool")
    answer = ask_weather_assistant("去旅行一般几点起床合适？")
    print("最终回答:\n" + answer)


