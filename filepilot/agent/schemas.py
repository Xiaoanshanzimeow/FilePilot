#JSON Schema 规范 AI 的发送行为。
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "read_csv",
            "description": "读取 CSV 文件，返回行列表。每行是一个 dict。",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "CSV 文件路径，如 data/users.csv"
                    },
                    "encoding":{
                        "type":"string",
                        "description":"文件编码格式，默认 utf-8-sig。如果遇到编码错误（file_encoding），请尝试传入 'gbk' 或 'gb2312'。"
                    }
                },
                "required": ["path"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "read_json",
            "description": "读取 JSON 文件并返回解析后的内容。",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "JSON 文件路径，如 data/orders.json"
                    }
                },
                "required": ["path"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "clean",
            "description": "清洗行列表：去重、去缺失、字段校验。",
            "parameters": {
                "type": "object",
                "properties": {
                    "rows": {
                        "type": "array",
                        "description": "要清洗的行列表",
                        "items": {"type": "object"}
                    },
                    "dedupe_by": {
                        "type": "string",
                        "description": "按哪个字段去重，如 email。不传则不去重。"
                    },
                    "required_fields": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "必须存在的字段列表，如 ['region']"
                    },
                    "drop_missing": {
                        "type": "boolean",
                        "description": "是否删除 required_fields 中任一字段为空的行，默认 true"
                    }
                },
                "required": ["rows"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "group_stats",
            "description": "按字段分组统计，支持 count 和 sum。",
            "parameters": {
                "type": "object",
                "properties": {
                    "rows": {
                        "type": "array",
                        "description": "要统计的行列表",
                        "items": {"type": "object"}
                    },
                    "group_by": {
                        "type": "string",
                        "description": "分组字段，**必须从输入中提取具体的列名，绝对禁止为空字符串**。"
                    },
                    "agg": {
                        "type": "string",
                        "enum": ["count", "sum"],
                        "description": "聚合方式：count 或 sum"
                    },
                    "value_field": {
                        "type": "string",
                        "description": "聚合的字段名。请注意：如果你发现用户要求的字段名与数据中的不完全一致，**请原样保留用户的错别字或错误字段，不要自行纠正**，系统的底层会自动处理。"
                    }
                },
                "required": ["rows", "group_by", "agg"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",         
            "description": "把数据写入 CSV 或 JSON 文件。",
            "parameters": {
                "type": "object",
                "properties": {
                    "filename": {          
                        "type": "string",
                        "description": "输出文件名，直接写文件名或子路径即可。例如 'report.csv' 或 'reports/january.csv'。不要包含外层 'output/' 前缀，因为系统会自动将其放入 output 目录。"
                    },
                    "data": {
                        "type": "array",
                        "description": "要写入的数据（dict 列表）",
                        "items": {"type": "object"}
                    },
                    "format": {          
                        "type": "string",
                        "enum": ["csv", "json"],
                        "description": "可选，显式指定格式。不传则根据 filename 后缀自动推断。"
                    }
                },
                "required": ["filename", "data"]
            }
        }
    }
]

#Pydantic 兜底校验 AI 的发送内容。
from pydantic import BaseModel,ValidationError
from typing import Optional,Any,Literal,Union
from filepilot.tools.contracts import success,failure

class ReadCsvArgs(BaseModel):
    path:str
    encoding: Optional[str] = "utf-8-sig"

class ReadJsonArgs(BaseModel):
    path:str

class CleanArgs(BaseModel):
    rows:list[dict[str,Any]]
    dedupe_by:Optional[str]=None #选填，默认是None
    required_fields:Optional[list[str]]=None
    drop_missing:Optional[bool]=True

class GroupStatsArgs(BaseModel):
    rows:list[dict[str,Any]]
    group_by:str
    agg:str="count"
    value_field:Optional[str]=None

class WriteArgs(BaseModel):
    filename:str
    data:Union[list[dict],dict]
    format:Optional[Literal["csv","json"]]=None

ARG_SCHEMAS={
    "read_csv":ReadCsvArgs,
    "read_json":ReadJsonArgs,
    "clean":CleanArgs,
    "group_stats":GroupStatsArgs,
    "write_file":WriteArgs
}

def _validate_args(name:str,args:dict):
    """
    name:工具函数名
    args:函数参数
    """
    schema=ARG_SCHEMAS.get(name) #查有没有这个name
    if not schema:
        return None,failure("unknown_tool",f"未知工具或未配置校验规则：{name}")
    try:
        validated=schema(**args) #schema对应的ReadCsvArgs等做检查
        return validated.model_dump(exclude_none=True),None #把Pydantic对象强行转换为Python字典，并把值为None去掉
    except ValidationError as e:
        return None,failure("invalid_arguments",str(e),detail=e.errors())

"""
输入 (name, args)
  ↓
[查字典] --> 没找到工具？ --> 🚨 返回 unknown_tool 错误
  ↓ 找到了
[过安检] --> AI传的类型不对/缺参数？ --> 🚨 返回 invalid_arguments 错误
  ↓ 完美通过
[洗数据] --> 把对象拍扁、去掉None
  ↓
输出 (纯净参数字典, None) --> 放行去执行真正的工具函数！
"""