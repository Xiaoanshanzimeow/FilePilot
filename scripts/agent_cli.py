import sys
from filepilot.agent.loop import run_agent

if __name__ == "__main__":
    query = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else input("需求> ")
    print(run_agent(query))