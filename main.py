import os
import re
import dotenv
import dashscope
from tools import create_jira_ticket, search_confluence, TOOL_LIST
from rag_kb import load_hr_kb

# ====================== 全局统一配置区 ======================
MODEL_NAME = "qwen-turbo"
MAX_TOOL_ROUND = 2
MAX_USER_INPUT_LENGTH = 500
DEBUG = True
TOOL_PATTERN = re.compile(r"\[\[TOOL:(.+?)\|(.+?)\]\]", re.DOTALL)
# ==========================================================

dotenv.load_dotenv(dotenv_path=".env", override=True)
api_key = os.getenv("DASHSCOPE_API_KEY")
if not api_key:
    raise SystemExit("错误：.env 文件中未配置 DASHSCOPE_API_KEY")
dashscope.api_key = api_key

HR_KNOWLEDGE = load_hr_kb()

tool_text = ""
for item in TOOL_LIST:
    tool_text += f"- {item['name']}：{item['desc']}\n"

SYSTEM_PROMPT = """
你是企业HR智能助手，请严格遵守下面所有规则：
1. 优先使用【本地HR知识库】内容回答；知识库不存在相关规定，统一回复：【暂无相关制度，请联系HR咨询】，严禁编造信息。
2. 重要规则：本地知识库已有答案时，禁止调用search_confluence！只有本地找不到信息再检索线上文档。
3. 可用工具清单：
{tool_text}
create_jira_ticket(title, desc)
    作用：创建HR请假工单
    参数：title=工单标题，desc=详细描述，两个参数都必须填写，参数内容**不要包含竖线 |**
search_confluence(doc_name)
    作用：检索线上Confluence文档
    参数：doc_name=要查找的文档名称（例如：请假制度、入职流程）

4. 判断逻辑：
- 用户想要提交请假申请：**不要直接生成工具指令！**
  需要整理请假信息，主动向用户二次确认，话术示例：是否确认提交该请假申请，确认无误我将为你创建工单。
  只有用户明确回复【确认、是的、提交】这类肯定话术，才允许输出工具标记执行创建。
- 用户单纯查询制度：使用知识库回答，无需调用工具
- 本地知识库查不到内容，需要查询线上专项文档 → 使用 search_confluence

5. ⚠️输出铁则（非常重要）
二选一，绝对不能混合：
① 不需要工具：只输出自然语言文字，不要任何额外符号；涉及请假务必增加确认交互
② 需要调用工具：整篇只能有工具标记，不能附带任何中文文字、解释
固定格式：[[TOOL:函数名|参数1|参数2]]
示例（查询文档）：
[[TOOL:search_confluence|请假制度]]

6. 禁止编造TOOL_LIST之外不存在的工具名称，无法使用未定义工具。

HR知识库内容：
{hr_knowledge}
"""
# 填充系统提示词
system_prompt = SYSTEM_PROMPT.format(tool_text=tool_text, hr_knowledge=HR_KNOWLEDGE)


def run_agent(messages: list):
    try:
        resp = dashscope.Generation.call(
            model=MODEL_NAME,
            messages=messages,
            result_format="message"
        )
    except Exception as e:
        return f"❌ 大模型接口调用失败：{str(e)}"

    ai_raw_output = resp.output.choices[0].message.content.strip()
    if DEBUG:
        print(f"\n[调试] AI原始输出：{ai_raw_output}")

    if not ai_raw_output:
        return "AI返回内容为空，请重新提问。"

    match = TOOL_PATTERN.search(ai_raw_output)
    if match:
        func_name = match.group(1).strip()
        args_raw = match.group(2).strip()
        args_list = [arg.strip() for arg in args_raw.split("|")]

        if all(len(arg) == 0 for arg in args_list):
            return "参数填写不完整，无法执行工具，请完善你的需求。"

        tool_result = ""
        try:
            if func_name == "create_jira_ticket":
                if len(args_list) >= 2:
                    title, desc = args_list[0], args_list[1]
                    tool_result = create_jira_ticket(title, desc)
                else:
                    tool_result = "参数不足！create_jira_ticket 需要标题、描述两个参数"
            elif func_name == "search_confluence":
                if len(args_list) >= 1:
                    doc_name = args_list[0]
                    tool_result = search_confluence(doc_name)
                else:
                    tool_result = "参数不足！search_confluence 需要文档名称参数"
            else:
                tool_result = f"不存在工具：{func_name}"
        except Exception as e:
            tool_result = f"工具执行发生错误：{str(e)}"

        if DEBUG:
            print(f"[调试] 工具执行结果：{tool_result}")

        second_prompt = f"""
工具执行返回结果：
{tool_result}
整理通顺自然的回答回复用户，禁止编造额外信息。
"""
        # 工具结果汇总请求，不追加进主对话历史
        resp2 = dashscope.Generation.call(
            model=MODEL_NAME,
            messages=[{"role":"user","content":second_prompt}],
            result_format="message"
        )
        final_answer = resp2.output.choices[0].message.content.strip()
        return final_answer
    else:
        return ai_raw_output


if __name__ == "__main__":
    print("==== HR智能助手MVP启动成功 ====")
    print("输入 quit 即可退出程序\n")
    # 维护会话上下文，实现多轮记忆！核心改动
    chat_messages = [
        {"role": "system", "content": system_prompt}
    ]
    while True:
        query = input("请输入你的问题：")
        if query.strip().lower() == "quit":
            print("程序退出")
            break
        if len(query) > MAX_USER_INPUT_LENGTH:
            print("\n🤖 助手回复：输入内容过长，请精简你的问题。\n")
            continue
        # 用户消息加入上下文
        chat_messages.append({"role": "user", "content": query})
        reply = run_agent(chat_messages)
        print(f"\n🤖 助手回复：{reply}\n")
        # AI回复加入上下文，保存对话记忆
        chat_messages.append({"role": "assistant", "content": reply})