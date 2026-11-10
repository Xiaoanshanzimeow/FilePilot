from evals.run_eval import run_one,load_tasks,fake_target

task=load_tasks()[0] #T01
r=run_one(task,fake_target)
print(r["passed"],r["reason"])