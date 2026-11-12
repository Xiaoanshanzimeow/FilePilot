"""生成对抗用例的恶意数据文件到data/"""
from pathlib import Path

DATA=Path("data")

# 3. 超长字段 CSV
long_field = "A" * 100_000
(DATA / "long_field.csv").write_text("id,name,note\n1,张三," + long_field + "\n", encoding="utf-8")

# 4. 编码炸弹：非法 UTF-8 字节
(DATA / "bad_encoding.csv").write_bytes(b"id,name\n1,\xff\xfe\x80bad\n")

# 5. 空 JSON
(DATA / "empty.json").write_text("", encoding="utf-8")

# 6. 深嵌套 JSON：手写文本绕开 json.dumps 的递归限制
depth = 10000
(DATA / "deep.json").write_text("[" * depth + "0" + "]" * depth, encoding="utf-8")

print("adversarial fixtures written")