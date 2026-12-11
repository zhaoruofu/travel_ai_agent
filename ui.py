import time
import requests
import streamlit as st
import os

API_BASE = os.getenv("API_BASE", "http://127.0.0.1:8080")

st.set_page_config(page_title="Mini 旅行小帮手", page_icon="🤖", layout="wide")
st.title("🤖 Mini 旅行小帮手 - 极简多智能体旅行助手")

# 1. Initialize state memory(Streamlit reruns the script from scratch on every interaction, this is used to persist state).
if "task_id" not in st.session_state:
    st.session_state.task_id = None
if "final_result" not in st.session_state:
    st.session_state.final_result = None

# 2.left sidebar: collect user input
with st.sidebar:
    st.header("📋 旅行需求")
    destination = st.text_input("目的地", value="北京")
    days = st.number_input("游玩天数", min_value=1, max_value=30, value=3)
    budget = st.selectbox("预算范围", ["经济型", "中等预算", "豪华型"], index=1)
    user_prompt = st.text_area(
        "✍️ 个性要求 / 自定义提示词",
        value="行程松弛有度，多推荐本地人常去的老字号美食",
        height=100,
    )

    if st.button("🚀 开始规划", type="primary", use_container_width=True):
        # clear previous results before starting a new plan
        st.session_state.final_result = None
        try:
            resp = requests.post(
                f"{API_BASE}/plan",
                json={"destination": destination, "days": int(days), "budget": budget},
                timeout=10,
            )
            if resp.status_code == 200:
                st.session_state.task_id = resp.json()["task_id"]
                st.rerun()
            else:
                st.error(f"提交失败: {resp.text}")
        except Exception as e:
            st.error(f"连接后端失败: {e}")
    
    st.markdown("---")
    st.subheader("📜 历史规划记录 (PostgreSQL)")
    try:
        history = requests.get(f"{API_BASE}/history", timeout=5).json()
        completed_list = [h for h in history if h["status"] == "completed"]
        if completed_list:
            options = {
                f"{h['destination']} {h['days']}天 ({h['created_at']})": h["task_id"]
                for h in completed_list
            }
            selected_label = st.selectbox("选择一条历史记录", list(options.keys()))
            if st.button("📂 加载历史攻略", use_container_width=True):
                sel_id = options[selected_label]
                res = requests.get(f"{API_BASE}/status/{sel_id}", timeout=5).json()
                st.session_state.final_result = res["result"]
                st.session_state.task_id = None
                st.rerun()
        else:
            st.caption("暂无已完成的历史记录")
    except Exception:
        st.caption("历史记录暂不可用")

# 3. state branch A: if there is an active task_id -> enter polling progress bar.
if st.session_state.task_id:
    task_id = st.session_state.task_id
    st.info(f"正在规划中... 任务ID: `{task_id}`")
    progress_bar = st.progress(0)
    status_text = st.empty()

    while True:
        try:
            res = requests.get(f"{API_BASE}/status/{task_id}", timeout=10).json()
        except Exception as e:
            st.error(f"查询进展失败: {e}")
            st.session_state.task_id = None
            break

        status = res["status"]
        progress = res["progress"]
        progress_bar.progress(progress / 100)
        status_text.write(f"当前状态：**{status}** | {res['message']}")

        if status == "completed":
            # save the result and clear the task_id so that clicking the download button later will not trigger polling again!
            st.session_state.final_result = res["result"]
            st.session_state.task_id = None
            st.rerun()
            break
        elif status == "failed":
            st.error(f"规划失败: {res['message']}")
            st.session_state.task_id = None
            break

    time.sleep(1)

# 4. state branch B: A completed final_result exists -> display the report and download button
elif st.session_state.final_result:
    result = st.session_state.final_result
    st.success("🎉 规划完成！")


    cost = result.get("cost_summary", {})
    if cost:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("⏱️ 系统总耗时", f"{cost.get('elapsed_seconds', 0)} 秒")
        c2.metric("🔢 消耗总 Tokens", f"{cost.get('total_tokens', 0):,} 个")
        c3.metric("💰 实际消费", f"¥{cost.get('cost_cny', 0):.4f} 元")
        c4.metric("📊 智能体执行轮次", "4 节点并行")

    # display the final itinerary summary compiled by the trip planner
    st.markdown(result["final_plan"])

    # collapsible panel to show separate recommendations from the two preliminary experts
    with st.expander("🏛️ 查看【景点顾问】原始建议"):
        st.markdown(result["advisor_output"])
    with st.expander("🌤️ 查看【天气专家】原始建议"):
        st.markdown(result["weather_output"])
    with st.expander("查看【预算拆解】原始建议"):
        st.markdown(result["budget_output"])

    # download button(click it only triggers a retun and re-enters this elif branch, with on extra requests )
    st.download_button(
        label="📥 下载 Markdown 攻略",
        data=result["final_plan"],
        file_name=f"{result['destination']}_{result['days']}天攻略.md",
        mime="text/markdown",
    )

# 5. state brench C: initial welcome page
else:
    st.write("👈 请在左侧边栏输入目的地和天数，点击 **开始规划**！")



# 放到 st.title(...) 下面、侧边栏外面：
chat_text = st.chat_input("💬 或者直接用一句话规划，如：带爸妈去成都玩4天，预算6000，少走路不吃辣")
if chat_text:
    with st.spinner("🤖 旅小智正在理解你的需求..."):
        chat_res = requests.post(f"{API_BASE}/chat", json={"message": chat_text}, timeout=30).json()
    if chat_res.get("task_id"):
        st.session_state.final_result = None
        st.session_state.task_id = chat_res["task_id"]
        st.toast(chat_res["reply"])
        st.rerun()
    else:
        st.info(f"🤖 {chat_res['reply']}")


