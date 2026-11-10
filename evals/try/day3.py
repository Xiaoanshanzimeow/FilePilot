from evals.run_eval import run_one,load_tasks

task=load_tasks()[6] #T07
r=run_one(task)
print(r)