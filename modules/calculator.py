"""
计算通道模块
支持用户自定义计算公式，将输入值转换为输出值
"""

import math

class Calculator:
    """计算公式计算器"""
    
    def __init__(self):
        self.calculations = {}  # 计算通道配置
        self.cache = {}  # 缓存计算结果
        
    def add_calculation(self, calc_id, config):
        """添加或更新计算通道"""
        self.calculations[calc_id] = config
        return True
    
    def remove_calculation(self, calc_id):
        """删除计算通道"""
        if calc_id in self.calculations:
            del self.calculations[calc_id]
        if calc_id in self.cache:
            del self.cache[calc_id]
        return True
    
    def calculate(self, calc_id, input_values):
        """执行计算
        
        Args:
            calc_id: 计算通道ID
            input_values: 字典，输入信号名到值的映射
            
        Returns:
            (成功, 消息, 计算结果)
        """
        if calc_id not in self.calculations:
            return False, f"计算通道 {calc_id} 不存在", None
        
        config = self.calculations[calc_id]
        
        try:
            # 准备变量
            vars_dict = {}
            
            # 添加输入变量
            for input_name, input_config in config.get("inputs", {}).items():
                if input_name in input_values:
                    vars_dict[input_name] = float(input_values[input_name])
                elif "default" in input_config:
                    vars_dict[input_name] = float(input_config["default"])
                else:
                    return False, f"输入 {input_name} 无数据且无默认值", None
            
            # 添加常量
            for const_name, const_value in config.get("constants", {}).items():
                vars_dict[const_name] = float(const_value)
            
            # 添加数学函数
            vars_dict.update({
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
                "pi": math.pi,
                "e": math.e
            })
            
            # 执行计算
            formula = config["formula"]
            result = eval(formula, {"__builtins__": {}}, vars_dict)
            
            # 应用输出转换
            output_scale = config.get("output_scale", 1)
            output_offset = config.get("output_offset", 0)
            final_result = result * output_scale + output_offset
            
            # 限制范围
            output_min = config.get("output_min", None)
            output_max = config.get("output_max", None)
            
            if output_min is not None:
                final_result = max(output_min, final_result)
            if output_max is not None:
                final_result = min(output_max, final_result)
            
            # 缓存结果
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
        return self.cache.get(calc_id)
    
    def get_all_calculations(self):
        """获取所有计算通道配置"""
        return self.calculations
    
    def clear_cache(self):
        """清空缓存"""
        self.cache.clear()


# 全局计算器实例
calculator = Calculator()


def add_calculation_channel(calc_id, config):
    """添加计算通道（对外接口）"""
    return calculator.add_calculation(calc_id, config)


def remove_calculation_channel(calc_id):
    """删除计算通道（对外接口）"""
    return calculator.remove_calculation(calc_id)


def calculate_channel(calc_id, input_values):
    """执行计算（对外接口）"""
    return calculator.calculate(calc_id, input_values)


def get_calculation_result(calc_id):
    """获取计算结果（对外接口）"""
    return calculator.get_cached_result(calc_id)


def get_all_calculations():
    """获取所有计算通道（对外接口）"""
    return calculator.get_all_calculations()