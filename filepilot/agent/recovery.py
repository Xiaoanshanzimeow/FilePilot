from filepilot.agent.errors import ErrorType,RECOVERY_POLICY,classify

MAX_RETRIES=2

class RecoveryDecision:
    def __init__(self,action:str,reason:str,payload:dict=None):
        """
        action:怎么做
        reason:为什么做
        payload:额外携带数据
        """
        #注意区分类变量和实例变量
        self.action=action
        self.reason=reason
        self.payload=payload or {}

    def __repr__(self):
        return f"RecoveryDecision(action={self.action},reason={self.reason})"

def decide_recovery(error_type:ErrorType,context:dict)->RecoveryDecision:
    """
    根据错误类型+上下文决定恢复动作
    error_type:错误类型
    context:context 包含：tool_name, args, attempt(重试次数), plan, available_files 等
    """
    policies=RECOVERY_POLICY.get(error_type,["report"])
    attempt=context.get("attempt",0)

    for action in policies:
        #重试类
        if action=="retry" and attempt<MAX_RETRIES:
            return RecoveryDecision("retry",f"{error_type}允许重试，第{attempt+1}次")
        #attempt 确实是由外部（主循环 loop.py）传进去的，并且当工具失败后，也是由外部负责给它加 1。
        if action=="retry_once" and attempt<1:
            return RecoveryDecision("retry",f"{error_type}允许重试一次")

        #文件编码类
        if action=="retry_with_encoding":
            return RecoveryDecision("retry_with_encoding","编码错误，尝试换GBK/GB2312重试",{"encodings":["gbk","gb2312"]})
        #猜字段类
        if action=="detect_similar_field":
            return RecoveryDecision("detect_similar_field","字段缺失，尝试从表头找近似字段",{"missing":context.get("missing_field")})

        #value_field缺失类
        if action=="infer_arg":
            return RecoveryDecision("infer_arg","缺失参数value_field，尝试从数据推断",{"tool":context.get("tool_name")})
        #参数重新生成类
        if action=="regenerate_args":
            return RecoveryDecision("regenerate_args","参数或格式非法，模型重新生成")

        #需要问用户类
        if action=="ask_user": #寻求协助，任务继续
            return RecoveryDecision("ask_user",f"{error_type}需要用户补充信息")

        #建议找相似文件类
        if action=="suggest_similar":
            return RecoveryDecision("suggest_similar","文件不存在，查找相似文件后询问用户")

        #直接报告类
        if action=="report": #宣告死亡，任务终止
            return RecoveryDecision("report",f"{error_type}无法自动恢复，报告给用户")

    return RecoveryDecision("report",f"{error_type}没有可用恢复策略")