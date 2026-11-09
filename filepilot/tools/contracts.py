"""统一返回契约---对AI进行行为约束"""

#不论结果如何，统一返回{ok,data,error,metrics}

def success(data,metrics=None):
    return {
        "ok":True,
        "data":data,
        "error":None,
        "metrics":metrics or {} #性能监控，如工具执行花费时间/消耗token
    }

def failure(error_type:str,message:str,detail=None,metrics=None):
    return {
        "ok":False,
        "data":None,
        "error":{
            "type":error_type,
            "message":message,
            "detail":detail
        },
        "metrics":metrics
    }
