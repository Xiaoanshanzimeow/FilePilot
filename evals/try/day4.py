from evals.run_eval import load_tasks,run_one,TASKS_EXT

task=load_tasks(TASKS_EXT)[1]
r=run_one(task)
print(r)