import json
from pathlib import Path

TASKS = Path("evals/tasks.jsonl")
TASKS_EXT = Path("evals/tasks_ext.jsonl")

REQUIRED_TOP = {"id", "category", "difficulty", "setup", "input", "expected", "tags"}

# 回归集：冻结的30条，分布必须保持不变，否则收敛曲线不可比
VALID_CATEGORIES = {"单步", "多步依赖", "坑数据", "需澄清", "需自纠错"}
EXPECTED_DIST = {"单步": 6, "多步依赖": 8, "坑数据": 6, "需澄清": 5, "需自纠错": 5}

# 扩展集：新增能力用例，独立于回归集报告
VALID_CATEGORIES_EXT = {"多轮澄清","开放质量","对抗"}
EXPECTED_DIST_EXT = {"多轮澄清": 1,"开放质量":1,"对抗":6}


def validate_file(path, valid_categories, expected_dist, label):
    if not path.exists():
        raise SystemExit(f"not found: {path}")

    ids = set()
    cats = {}
    errors = []

    for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if not line:
            continue

        try:
            task = json.loads(line)
        except json.JSONDecodeError as e:
            errors.append(f"line {line_no}: invalid JSON: {e}")
            continue

        missing = REQUIRED_TOP - task.keys()
        if missing:
            errors.append(f"line {line_no} ({task.get('id', '?')}): missing {sorted(missing)}")
            continue

        if task["id"] in ids:
            errors.append(f"line {line_no}: duplicate id {task['id']}")
        ids.add(task["id"])

        if task["category"] not in valid_categories:
            errors.append(f"{task['id']}: invalid category {task['category']}")
        else:
            cats.setdefault(task["category"], []).append(task["id"])

        if not isinstance(task["expected"], dict):
            errors.append(f"{task['id']}: expected must be dict")

        # 澄清类必须有 question_keywords
        if task["category"] == "需澄清":
            if not task["expected"].get("needs_clarification"):
                errors.append(f"{task['id']}: 需澄清 but needs_clarification not true")
            if not task["expected"].get("question_keywords"):
                errors.append(f"{task['id']}: 需澄清 but question_keywords empty")

        # 自纠错类必须有 recovery
        if task["category"] == "需自纠错":
            if "recovery" not in task["expected"]:
                errors.append(f"{task['id']}: 需自纠错 but no recovery")
            else:
                rec = task["expected"]["recovery"]
                if "expected_error" not in rec or "recovery_any_of" not in rec:
                    errors.append(f"{task['id']}: recovery missing keys")

        # 多轮澄清类必须有 followup_answer 和 clarify_first
        if task["category"] == "多轮澄清":
            if not task.get("followup_answer"):
                errors.append(f"{task['id']}: 多轮澄清 but followup_answer empty")
            if not task.get("clarify_first"):
                errors.append(f"{task['id']}: 多轮澄清 but clarify_first not true")

    if errors:
        print(f"❌ {label} validation failed:")
        for e in errors:
            print("  -", e)
        raise SystemExit(1)

    print(f"✅ {label}: total tasks: {len(ids)}")
    for cat in valid_categories:
        got = len(cats.get(cat, []))
        want = expected_dist[cat]
        mark = "✅" if got == want else "❌"
        print(f"  {mark} {cat}: {got} (期望 {want})")

    for cat, want in expected_dist.items():
        if len(cats.get(cat, [])) != want:
            raise SystemExit(f"❌ {label} {cat} count mismatch")

    print(f"✅ {label} distribution ok")


def main():
    validate_file(TASKS, VALID_CATEGORIES, EXPECTED_DIST, "回归集")
    validate_file(TASKS_EXT, VALID_CATEGORIES_EXT, EXPECTED_DIST_EXT, "扩展集")
    print("✅ all tasks passed static validation")


if __name__ == "__main__":
    main()