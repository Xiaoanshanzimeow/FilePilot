#python -m tests.test_tools
from filepilot.agent.schemas import TOOLS

print(len(TOOLS))
print(TOOLS[0]["function"]["name"])