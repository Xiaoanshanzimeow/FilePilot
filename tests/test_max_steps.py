from filepilot.agent.loop import  run_agent

def test_max_steps_min():
    result=run_agent(
        "读取 data/users.csv，按 email 去重，删除 region 缺失的行，按 region 分组计数，把结果写到 output/region_count.csv",
        1)

    assert "任务未完成" in result