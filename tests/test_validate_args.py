from filepilot.agent.schemas import _validate_args

def test_unknown_tool():
    """测试未知工具拦截"""
    name="delete_file"
    args={}

    validated_args,arg_error=_validate_args(name,args)

    assert validated_args is None
    assert arg_error["ok"] is False
    assert arg_error["error"]["type"]=="unknown_tool"
    
def test_invalid_args():
    """测试参数校验"""
    name="read_csv"
    args={}

    validated_args,arg_error=_validate_args(name,args)

    assert validated_args is None
    assert arg_error["ok"] is False
    assert arg_error["error"]["type"]=="invalid_arguments"

def test_valid_tool():
    """测试正常工具放行"""
    name="read_csv"
    args={"path":"data/users.csv"}

    validated_args,arg_error=_validate_args(name,args)

    assert validated_args=={"path":"data/users.csv"}
    assert arg_error is None