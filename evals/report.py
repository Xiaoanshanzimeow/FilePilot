from collections import Counter
from pathlib import Path

RESULTS=Path("evals/results")

def _metric(r,key,default=0):
    m=r.get("metrics") or {}
    v=m.get(key)
    return v if v is not None else default

def render_report(results):
    L=["# FilePilot Eval 报告\n"]
    for set_name,label in(("regression","回归集（冻结30条）"),("extension","扩展集")):
        subset=[r for r in results if r.get("set")==set_name]
        if not subset:
            continue
        passed=sum(1 for r in subset if r["passed"])
        L.append(f"\n## {label}:通过 {passed}/{len(subset)}\n")

        by_cat={}
        for r in subset:
            by_cat.setdefault(r["category"],{"t":0,"p":0})
            by_cat[r["category"]]["t"]+=1
            by_cat[r["category"]]["p"]+=int(r["passed"])

        L.append("\n| 分类 | 通过/总数 | 通过率 |")
        L.append("|---|---|---|")
        for cat, d in by_cat.items():
            L.append(f"| {cat} | {d['p']}/{d['t']} | {d['p']/d['t']:.0%} |")

        avg_lat=sum(_metric(r,"latency_s") for r in subset) / len(subset)
        avg_cost=sum(_metric(r,"cost_tool_calls") for r in subset) / len(subset)
        rec_total=sum(_metric(r,"robustness") for r in subset)

        L.append("\n| 指标 | 均值/合计 |")
        L.append("|---|---|")
        L.append(f"| 平均耗时 |{avg_lat:.2f}s|")
        L.append(f"| 平均工具调用次数 |{avg_cost:.1f}|")
        L.append(f"| 触发自纠错次数合计 |{rec_total}|")

    failures=[r for r in results if not r["passed"]]
    L.append(f"\n## 失败原因 Top N （共{len(failures)}条失败）\n")
    for reason,cnt in Counter(r["reason"] for r in failures).most_common(5):
        L.append(f"- {cnt}× {reason[:80]}")
    return "\n".join(L)

def diff_with_previous(current,previous):
    if not previous:
        return ""
    cur={r["id"]:r for r in current if r.get("set")=="regression"}
    prev={r["id"]:r for r in previous if r.get("set")=="regression"}
    new_fail=[i for i,r in cur.items() if not r["passed"] and prev.get(i,{}).get("passed")]
    new_pass=[i for i,r in cur.items() if r["passed"] and not prev.get(i,{}).get("passed",False)]
    return "\n## 与上一版 diff\n\n"+f"- 新增失败：{new_fail or '无'}\n- 新修复：{new_pass or '无'}"

def write_report(results,previous=None):
    RESULTS.mkdir(parents=True,exist_ok=True)
    md=render_report(results)+diff_with_previous(results,previous)
    (RESULTS/"report.md").write_text(md,encoding="utf-8")

def render_stability(rows):
    """把run_stability的rows渲染成markdown表"""
    L=["# 稳定性测试报告\n"]
    L.append("\n| task | 分类 | 通过 | 通过率 | flaky | 挂的常见原因 |")
    L.append("|---|---|---|---|---|---|---|")
    for r in rows:
        top=";".join(f"{c}× {reason}"for reason,c in r["top_failure_reasons"][:2])
        flag="√" if r["flaky"] else ("×" if r["passed"]==0 else "")
        L.append(f"| {r['id']} | {r['category']} | {r['passed']}/{r['n']} | {r['rate']:.0%} | {flag} | {top or '-'} |")
    flaky=[r for r in rows if r["flaky"]]
    L.append(f"\nflaky用例：{len(flaky)}条 （{','.join(r['id'] for r in flaky) or '无'}）")
    return "\n".join(L)

def write_stability_report(rows):
    RESULTS.mkdir(parents=True,exist_ok=True)
    (RESULTS/"stability.md").write_text(render_stability(rows),encoding="utf-8")