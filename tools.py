# tools.py 正确内容
def create_jira_ticket(title: str, desc: str) -> str:
    return f"✅【模拟Jira工单已创建】标题:{title}, 描述:{desc}, 工单编号:TICK-{1001}"

def search_confluence(doc_name:str) -> str:
    mock_db = {
        "请假制度":"事假需要提前3天申请，病假提交病历。",
        "入职流程":"新员工上交身份证、学历证明材料。"
    }
    if doc_name in mock_db:
        return mock_db[doc_name]
    return "未找到该文档"

TOOL_LIST = [
    {
        "name":"create_jira_ticket",
        "desc":"创建HR请假工单，参数title工单标题，desc工单描述"
    },
    {
        "name":"search_confluence",
        "desc":"查询内部知识库，参数doc_name文档名称"
    }
]