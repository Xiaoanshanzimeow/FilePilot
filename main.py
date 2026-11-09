import sys
from filepilot.agent.loop import run_agent

def main():
    #命令行模式（有参数）
    if len(sys.argv)>1: #用户敲命令行时，所有单词按空格切开后组成的一个列表;sys.argv[0]永远是main.py
        user_input=",".join(sys.argv[1:])
        print(run_agent(user_input))
        return

    #交互模式->支持连续多任务
    print("文件处理Agent（输入exit退出）")
    while True:
        try:
            user_input=input("\n需求>").strip() #.strip()去除首尾空格
        except (EOFError,KeyboardInterrupt):
            print("\n再见")
        if not user_input:
            continue
        if user_input.lower() in ("exit","quit","q"):
            break

        try:
            result=run_agent(user_input)
        except Exception as e:
            print(f"执行出错：{e}")
            continue

        print("\n=====结果=====")
        print(result)

if __name__=="__main__":
    main()