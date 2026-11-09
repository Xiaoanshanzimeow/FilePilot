#python -m scripts.pipeline_no_llm
from filepilot.tools.cleaners import clean
from filepilot.tools.readers import read_csv
from filepilot.tools.stats import group_stats
from filepilot.tools.writers import write_file

#1.读取
r=read_csv("data/user.csv")
assert r["ok"] is True,r

#2.去重email，且必须包含region
c=clean(r["data"],"email",["region"])
assert c["ok"] is True,c

#3.分组统计，按region
s=group_stats(c["data"],"region","count")
assert s["ok"] is True,s

#4.写入
w=write_file("output/region_count.csv",s["data"])
assert w["ok"] is True,w

print("pipeline ok")