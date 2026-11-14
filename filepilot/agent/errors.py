from enum import Enum

class ErrorType(str, Enum):
    # 1. 文件与安全类 (File & Security)
    FILE_NOT_FOUND = "file_not_found"
    FILE_EMPTY="empty_file"
    FILE_ENCODING="file_encoding"
    INVALID_FILENAME = "invalid_filename"
    SECURITY_ERROR = "security_error"
    
    # 2. 数据内容类 (Data & Content)
    MISSING_FIELD = "missing_field"
    INVALID_INPUT = "invalid_input"
    INVALID_DATA = "invalid_data"
    JSON_DECODE = "json_decode_error"
    
    # 3. 参数与配置类 (Argument & Config)
    MISSING_PARAM = "missing_param"
    INVALID_AGG = "invalid_agg"
    INVALID_FORMAT = "invalid_format"
    
    # 4. 工具执行类 (Tool Execution)
    TOOL_EXECUTION = "tool_execution"
    MAX_STEPS="max_steps"

    # 5. 规划类
    PLAN_VIOLATION="plan_violation"

    # 6. 验证类
    VALIDATION_FAILED="validation_failed"

    # 6. 兜底未知 (Unknown)
    UNKNOWN = "unknown"


# 映射表：把你代码里各写各的“方言”，翻译成上面的“普通话”
ERROR_MAP = {
    # ============ readers.py ============
    "file_not_found": ErrorType.FILE_NOT_FOUND,
    "file_encoding": ErrorType.FILE_ENCODING,
    "read_csv_error": ErrorType.TOOL_EXECUTION,    # 读取底层崩溃，归为执行类
    "json_decode_error": ErrorType.JSON_DECODE,
    "read_json_error": ErrorType.TOOL_EXECUTION,
    "empty_file": ErrorType.FILE_EMPTY,
    "csv_empty": ErrorType.FILE_EMPTY,
    
    # ============ cleaners.py ============
    "invalid_input": ErrorType.INVALID_INPUT,
    "not_a_list": ErrorType.INVALID_INPUT,
    "missing_field": ErrorType.MISSING_FIELD,
    
    # ============ stats.py ============
    "invalid_agg": ErrorType.INVALID_AGG,
    "missing_param": ErrorType.MISSING_PARAM,
    
    # ============ writers.py ============
    "invalid_filename": ErrorType.INVALID_FILENAME,
    "security_error": ErrorType.SECURITY_ERROR,
    "invalid_format": ErrorType.INVALID_FORMAT,
    "invalid_data": ErrorType.INVALID_DATA,
    "write_error": ErrorType.TOOL_EXECUTION,       # 写入底层崩溃，归为执行类

    # ============ loop.py ============
    "plan_violation": ErrorType.PLAN_VIOLATION,
    "tool_execution_error": ErrorType.TOOL_EXECUTION,
    "max_steps": ErrorType.MAX_STEPS,
}

def classify(result:dict)->ErrorType:
    """从工具返回的{ok,error}中提取统一的错误"""
    if result.get("ok"):
        return None
    raw=(result.get("error") or {}).get("type","unknown") #error可能是None，不是dict
    return ERROR_MAP.get(raw,ErrorType.UNKNOWN)

RECOVERY_POLICY = {
    # 找不到文件 -> 问用户，或者猜一下是不是路径写错了
    ErrorType.FILE_NOT_FOUND: ["ask_user"],

    #文件为空
    ErrorType.FILE_EMPTY: ["report"],

    #文件编码错误
    ErrorType.FILE_ENCODING: ["retry_with_encoding"],
    
    # 文件名非法/安全拦截 -> 这个绝对不能重试，直接报告（防黑客）
    ErrorType.INVALID_FILENAME: ["report"],
    ErrorType.SECURITY_ERROR: ["report"],
    
    # 缺字段 -> 找找有没有相似拼写，或者问用户
    ErrorType.MISSING_FIELD: ["detect_similar_field", "ask_user"],
    
    # 数据格式错/解析错 -> 没办法，只能报告
    ErrorType.INVALID_INPUT: ["report"],
    ErrorType.INVALID_DATA: ["report"],
    ErrorType.JSON_DECODE: ["report"],
    
    # 缺参数/聚合方式不对 -> 让大模型重新生成一次参数
    ErrorType.MISSING_PARAM: ["infer_arg","regenerate_args"],
    ErrorType.INVALID_AGG: ["regenerate_args"],
    ErrorType.INVALID_FORMAT: ["regenerate_args"],
    
    # 工具内部执行报错（比如网络抖动） -> 允许重试一次
    ErrorType.TOOL_EXECUTION: ["retry_once"],

    # 规划错误 -> 重试
    ErrorType.PLAN_VIOLATION: ["retry"],

    # 步数耗尽 -> 直接报告
    ErrorType.MAX_STEPS: ["report"],
    
    # 完全未知 -> 直接报告
    ErrorType.UNKNOWN: ["report"],
}