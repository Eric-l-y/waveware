"""
计算通道模块
支持用户自定义计算公式，将输入值转换为输出值
"""

import ast
import math
import operator
import threading

ALLOWED_FUNCTIONS = {
    "abs": abs,
    "round": round,
    "min": min,
    "max": max,
    "sqrt": math.sqrt,
    "exp": math.exp,
    "log": math.log,
    "log10": math.log10,
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "asin": math.asin,
    "acos": math.acos,
    "atan": math.atan,
    "radians": math.radians,
    "degrees": math.degrees,
}

ALLOWED_CONSTANTS = {
    "pi": math.pi,
    "e": math.e,
}

_BIN_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
}

_UNARY_OPS = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
    ast.Not: operator.not_,
}

_CMP_OPS = {
    ast.Eq: operator.eq,
    ast.NotEq: operator.ne,
    ast.Lt: operator.lt,
    ast.LtE: operator.le,
    ast.Gt: operator.gt,
    ast.GtE: operator.ge,
}

_MAX_AST_DEPTH = 32
_MAX_EXPONENT = 1000.0


def _validate_ast(node, depth=0):
    if depth > _MAX_AST_DEPTH:
        raise ValueError("公式嵌套过深")
    if isinstance(node, ast.Expression):
        _validate_ast(node.body, depth + 1)
    elif isinstance(node, ast.Constant):
        if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
            raise ValueError("公式中仅允许数字常量")
        if not math.isfinite(float(node.value)):
            raise ValueError("公式常量必须是有限数字")
    elif isinstance(node, ast.Name):
        if node.id.startswith("_"):
            raise ValueError(f"不允许的变量名: {node.id}")
    elif isinstance(node, ast.BinOp):
        if type(node.op) not in _BIN_OPS and not isinstance(node.op, ast.Pow):
            raise ValueError("不支持的二元运算符")
        _validate_ast(node.left, depth + 1)
        _validate_ast(node.right, depth + 1)
        if isinstance(node.op, ast.Pow) and isinstance(node.right, ast.Constant):
            if abs(float(node.right.value)) > _MAX_EXPONENT:
                raise ValueError("指数超出允许范围")
    elif isinstance(node, ast.UnaryOp):
        if type(node.op) not in _UNARY_OPS:
            raise ValueError("不支持的一元运算符")
        _validate_ast(node.operand, depth + 1)
    elif isinstance(node, ast.BoolOp):
        _validate_ast(node.values[0], depth + 1)
        for val in node.values[1:]:
            _validate_ast(val, depth + 1)
    elif isinstance(node, ast.Compare):
        _validate_ast(node.left, depth + 1)
        for op in node.ops:
            if type(op) not in _CMP_OPS:
                raise ValueError("不支持的比较运算符")
        for comp in node.comparators:
            _validate_ast(comp, depth + 1)
    elif isinstance(node, ast.IfExp):
        _validate_ast(node.test, depth + 1)
        _validate_ast(node.body, depth + 1)
        _validate_ast(node.orelse, depth + 1)
    elif isinstance(node, ast.Call):
        if not isinstance(node.func, ast.Name) or node.func.id not in ALLOWED_FUNCTIONS:
            raise ValueError("公式中包含不允许的函数调用")
        if node.keywords:
            raise ValueError("公式函数不支持关键字参数")
        for arg in node.args:
            _validate_ast(arg, depth + 1)
    else:
        raise ValueError("公式包含不支持的语法")


def validate_formula(formula):
    """校验计算公式是否合法且仅使用白名单 AST 节点。"""
    text = str(formula or "").strip()
    if not text:
        return False, "计算公式不能为空"
    try:
        tree = ast.parse(text, mode="eval")
        _validate_ast(tree)
        return True, ""
    except SyntaxError as exc:
        return False, f"公式语法错误: {exc.msg}"
    except ValueError as exc:
        return False, str(exc)


def _eval_node(node, vars_dict):
    if isinstance(node, ast.Expression):
        return _eval_node(node.body, vars_dict)
    if isinstance(node, ast.Constant):
        return float(node.value)
    if isinstance(node, ast.Name):
        if node.id in vars_dict:
            return vars_dict[node.id]
        if node.id in ALLOWED_CONSTANTS:
            return ALLOWED_CONSTANTS[node.id]
        raise ValueError(f"未定义的变量: {node.id}")
    if isinstance(node, ast.BinOp):
        left = _eval_node(node.left, vars_dict)
        right = _eval_node(node.right, vars_dict)
        if isinstance(node.op, ast.Pow):
            if abs(right) > _MAX_EXPONENT:
                raise ValueError("指数超出允许范围")
            return left ** right
        return _BIN_OPS[type(node.op)](left, right)
    if isinstance(node, ast.UnaryOp):
        operand = _eval_node(node.operand, vars_dict)
        return _UNARY_OPS[type(node.op)](operand)
    if isinstance(node, ast.BoolOp):
        if isinstance(node.op, ast.And):
            res = True
            for val in node.values:
                res = _eval_node(val, vars_dict)
                if not res:
                    return res
            return res
        res = False
        for val in node.values:
            res = _eval_node(val, vars_dict)
            if res:
                return res
        return res
    if isinstance(node, ast.Compare):
        left = _eval_node(node.left, vars_dict)
        for op, comp in zip(node.ops, node.comparators):
            right = _eval_node(comp, vars_dict)
            if not _CMP_OPS[type(op)](left, right):
                return False
            left = right
        return True
    if isinstance(node, ast.IfExp):
        cond = _eval_node(node.test, vars_dict)
        return _eval_node(node.body if cond else node.orelse, vars_dict)
    if isinstance(node, ast.Call):
        func = ALLOWED_FUNCTIONS[node.func.id]
        args = [_eval_node(arg, vars_dict) for arg in node.args]
        return func(*args)
    raise ValueError("公式包含不支持的语法")


def _safe_eval(formula, vars_dict):
    tree = ast.parse(str(formula or "").strip(), mode="eval")
    _validate_ast(tree)
    value = float(_eval_node(tree, vars_dict))
    if not math.isfinite(value):
        raise ValueError("计算结果不是有限数字")
    return value


class Calculator:
    """计算公式计算器"""

    def __init__(self):
        self.calculations = {}  # 计算通道配置
        self.cache = {}  # 缓存计算结果
        self._lock = threading.RLock()

    def sync_calculations(self, calculations):
        """与持久化配置同步计算通道"""
        with self._lock:
            self.calculations = dict(calculations or {})
            for cid in list(self.cache):
                if cid not in self.calculations:
                    del self.cache[cid]
        return True

    def add_calculation(self, calc_id, config):
        """添加或更新计算通道"""
        with self._lock:
            self.calculations[calc_id] = config
        return True

    def remove_calculation(self, calc_id):
        """删除计算通道"""
        with self._lock:
            existed = calc_id in self.calculations
            if existed:
                del self.calculations[calc_id]
            self.cache.pop(calc_id, None)
            return existed

    def calculate(self, calc_id, input_values, config=None):
        """执行计算
        
        Args:
            calc_id: 计算通道ID
            input_values: 字典，输入信号名到值的映射
            config: 可选，直接传入计算通道配置
            
        Returns:
            (成功, 消息, 计算结果)
        """
        with self._lock:
            if config is None:
                config = self.calculations.get(calc_id)
                if config is None:
                    from modules.channel_manager import load_config
                    config = load_config().get("calculations", {}).get(calc_id)
            if config is None:
                return False, f"计算通道 {calc_id} 不存在", None
        
        try:
            # 准备变量
            vars_dict = {}
            
            # 添加输入变量
            for input_name, input_config in config.get("inputs", {}).items():
                if input_name in input_values:
                    val = float(input_values[input_name])
                elif "default" in input_config:
                    val = float(input_config["default"])
                else:
                    return False, f"输入 {input_name} 无数据且无默认值", None
                if not math.isfinite(val):
                    return False, f"输入 {input_name} 不是有限数字", None
                vars_dict[input_name] = val

            # 添加常量
            for const_name, const_value in config.get("constants", {}).items():
                val = float(const_value)
                if not math.isfinite(val):
                    return False, f"常量 {const_name} 不是有限数字", None
                vars_dict[const_name] = val

            # 执行安全公式计算
            formula = config["formula"]
            result = _safe_eval(formula, vars_dict)

            # 应用输出转换
            output_scale = float(config.get("output_scale", 1))
            output_offset = float(config.get("output_offset", 0))
            final_result = result * output_scale + output_offset
            if not math.isfinite(final_result):
                return False, "输出转换结果不是有限数字", None
            
            # 限制范围
            output_min = config.get("output_min", None)
            output_max = config.get("output_max", None)
            
            if output_min is not None:
                final_result = max(output_min, final_result)
            if output_max is not None:
                final_result = min(output_max, final_result)
            
            # 缓存结果
            with self._lock:
                self.cache[calc_id] = final_result

            return True, "计算成功", final_result
            
        except ZeroDivisionError:
            return False, "除以零错误", None
        except ValueError as e:
            return False, f"数值错误: {str(e)}", None
        except Exception as e:
            return False, f"计算错误: {str(e)}", None
    
    def get_cached_result(self, calc_id):
        """获取缓存的计算结果"""
        with self._lock:
            return self.cache.get(calc_id)

    def get_all_calculations(self):
        """获取所有计算通道配置"""
        with self._lock:
            return dict(self.calculations)

    def clear_cache(self):
        """清空缓存"""
        with self._lock:
            self.cache.clear()


# 全局计算器实例
calculator = Calculator()


def add_calculation_channel(calc_id, config):
    """添加计算通道（对外接口）"""
    return calculator.add_calculation(calc_id, config)


def remove_calculation_channel(calc_id):
    """删除计算通道（对外接口）"""
    return calculator.remove_calculation(calc_id)


def calculate_channel(calc_id, input_values, config=None):
    """执行计算（对外接口）"""
    return calculator.calculate(calc_id, input_values, config=config)


def sync_calculations(calculations):
    """同步计算通道配置（对外接口）"""
    return calculator.sync_calculations(calculations)


def get_calculation_result(calc_id):
    """获取计算结果（对外接口）"""
    return calculator.get_cached_result(calc_id)


def get_all_calculations():
    """获取所有计算通道（对外接口）"""
    return calculator.get_all_calculations()