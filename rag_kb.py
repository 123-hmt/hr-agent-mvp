import os

def load_hr_kb():
    # 获取当前rag_kb.py所在文件夹，杜绝路径问题
    base_dir = os.path.dirname(os.path.abspath(__file__))
    file_path = os.path.join(base_dir, "kb_data", "hr_rule.txt")
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            content = f.read()
        return content
    except FileNotFoundError:
        return "知识库读取失败，请检查kb_data/hr_rule.txt是否存在"
    except Exception as e:
        return f"知识库异常：{str(e)}"