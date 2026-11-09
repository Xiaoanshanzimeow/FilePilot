import json
from pathlib import Path

DATA = Path("data")
DATA.mkdir(exist_ok=True)

# users.csv：12 行，含重复 email（Carol）和缺失 region（Frank, Ken）
users_csv = (
    "id,name,email,region\n"
    "1,Alice,alice@example.com,东\n"
    "2,Bob,bob@example.com,东\n"
    "3,Carol,carol@example.com,西\n"
    "4,Carol,carol@example.com,西\n"
    "5,Dave,dave@example.com,西\n"
    "6,Eve,eve@example.com,东\n"
    "7,Frank,frank@example.com,\n"
    "8,Grace,grace@example.com,北\n"
    "9,Heidi,heidi@example.com,北\n"
    "10,Ivan,ivan@example.com,东\n"
    "11,Judy,judy@example.com,东\n"
    "12,Ken,ken@example.com,\n"
)
(DATA / "users.csv").write_text(users_csv, encoding="utf-8")

# orders.json：7 条，含 1 条 amount=null
orders = [
    {"order_id": "o1", "user_id": "u1", "amount": 120},
    {"order_id": "o2", "user_id": "u1", "amount": 80},
    {"order_id": "o3", "user_id": "u2", "amount": None},
    {"order_id": "o4", "user_id": "u2", "amount": 200},
    {"order_id": "o5", "user_id": "u3", "amount": 50},
    {"order_id": "o6", "user_id": "u3", "amount": 60},
    {"order_id": "o7", "user_id": "u1", "amount": 150},
]
(DATA / "orders.json").write_text(
    json.dumps(orders, ensure_ascii=False, indent=2), encoding="utf-8"
)

# config.json
config = {"model": "deepseek-chat", "max_steps": 20, "output_dir": "output"}
(DATA / "config.json").write_text(
    json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8"
)

# empty.csv：0 字节
(DATA / "empty.csv").write_bytes(b"")

# header_only.csv：只有表头
(DATA / "header_only.csv").write_text("id,name,email,region\n", encoding="utf-8")

# with_commas.csv：含逗号和引号
with_commas = (
    "id,note\n"
    '1,"hello, world"\n'
    '2,"she said ""hi"""\n'
)
(DATA / "with_commas.csv").write_text(with_commas, encoding="utf-8")

# object.json：不是数组
(DATA / "object.json").write_text(
    json.dumps({"error": "not an array", "items": []}, ensure_ascii=False, indent=2),
    encoding="utf-8",
)

# gbk.csv：GBK 编码
(DATA / "gbk.csv").write_bytes("id,name\n1,张三\n2,李四\n".encode("gbk"))

print("eval data ready:", sorted(p.name for p in DATA.iterdir()))