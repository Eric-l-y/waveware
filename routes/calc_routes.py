"""
计算通道API路由
"""

from flask import Blueprint, request, jsonify
from modules.channel_manager import (
    delete_calculation as remove_persisted_calculation,
    load_config,
    save_calculation as persist_calculation,
)
from modules.calculator import (
    add_calculation_channel,
    remove_calculation_channel,
    calculate_channel,
    get_calculation_result,
    sync_calculations,
)

calc_bp = Blueprint('calc', __name__)


def _json():
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


@calc_bp.route("/api/calculations", methods=["GET"])
def list_calculations():
    """列出所有计算通道"""
    calculations = load_config().get("calculations", {})
    sync_calculations(calculations)
    return jsonify({
        "ok": True,
        "calculations": calculations
    })


@calc_bp.route("/api/calculations", methods=["POST"])
def create_calculation():
    """创建计算通道"""
    data = _json()

    if "id" not in data:
        return jsonify({"ok": False, "msg": "需要提供计算通道ID"}), 400

    calc_id = str(data["id"] or "").strip()
    config = data.get("config") if isinstance(data.get("config"), dict) else {}

    ok, msg, cleaned = persist_calculation(calc_id, config, create_only=True)
    if not ok:
        return jsonify({"ok": False, "msg": msg}), 400

    add_calculation_channel(calc_id, cleaned)
    return jsonify({
        "ok": True,
        "msg": f"计算通道 {calc_id} 创建成功",
        "id": calc_id,
        "config": cleaned,
    })


@calc_bp.route("/api/calculations/<calc_id>", methods=["PUT"])
def update_calculation(calc_id):
    """更新计算通道"""
    data = _json()
    if not data:
        return jsonify({"ok": False, "msg": "需要提供配置数据"}), 400

    config = data["config"] if isinstance(data.get("config"), dict) and "formula" not in data else data
    ok, msg, cleaned = persist_calculation(calc_id, config, create_only=False)
    if not ok:
        return jsonify({"ok": False, "msg": msg}), 400

    add_calculation_channel(calc_id, cleaned)
    return jsonify({
        "ok": True,
        "msg": f"计算通道 {calc_id} 更新成功",
        "config": cleaned,
    })


@calc_bp.route("/api/calculations/<calc_id>", methods=["DELETE"])
def delete_calculation(calc_id):
    """删除计算通道"""
    ok, msg = remove_persisted_calculation(calc_id)
    remove_calculation_channel(calc_id)
    return jsonify({"ok": ok, "msg": msg}), (200 if ok else 404)


@calc_bp.route("/api/calculations/<calc_id>/calculate", methods=["POST"])
def run_calculation(calc_id):
    """执行计算"""
    data = _json()
    input_values = data.get("inputs", {}) if isinstance(data.get("inputs"), dict) else {}
    calc_config = load_config().get("calculations", {}).get(calc_id)

    success, msg, result = calculate_channel(calc_id, input_values, config=calc_config)

    if success:
        return jsonify({
            "ok": True,
            "msg": msg,
            "result": result
        })
    else:
        return jsonify({"ok": False, "msg": msg}), 400


@calc_bp.route("/api/calculations/<calc_id>/result", methods=["GET"])
def get_result(calc_id):
    """获取计算结果"""
    result = get_calculation_result(calc_id)
    
    if result is not None:
        return jsonify({
            "ok": True,
            "result": result
        })
    else:
        return jsonify({
            "ok": False,
            "msg": f"计算通道 {calc_id} 无缓存结果"
        }), 404


@calc_bp.route("/api/calculations/examples", methods=["GET"])
def get_examples():
    """获取计算示例"""
    examples = {
        "4-20mA_to_percent": {
            "name": "4-20mA转百分比",
            "description": "将4-20mA信号转换为0-100%",
            "formula": "(mA_input - 4) / 16 * 100",
            "inputs": {
                "mA_input": {
                    "signal": "mA_signal",
                    "default": 12
                }
            },
            "output_signal": "percent_output",
            "output_unit": "%",
            "output_min": 0,
            "output_max": 100
        },
        "temperature_compensation": {
            "name": "温度补偿",
            "description": "温度传感器补偿计算",
            "formula": "raw_temp * 1.1 + 2.5",
            "inputs": {
                "raw_temp": {
                    "signal": "temperature_raw",
                    "default": 20
                }
            },
            "output_signal": "compensated_temp",
            "output_unit": "℃",
            "output_min": -50,
            "output_max": 150
        },
        "pressure_conversion": {
            "name": "压力转换",
            "description": "MPa转bar",
            "formula": "pressure_mpa * 10",
            "inputs": {
                "pressure_mpa": {
                    "signal": "pressure",
                    "default": 1
                }
            },
            "output_signal": "pressure_bar",
            "output_unit": "bar",
            "output_min": 0,
            "output_max": 100
        },
        "user_input_to_mA": {
            "name": "用户输入转4-20mA",
            "description": "将用户输入值转换为4-20mA信号",
            "formula": "user_value",
            "inputs": {
                "user_value": {
                    "signal": "user_setting",
                    "default": 50
                }
            },
            "output_signal": "mA_output",
            "output_unit": "mA",
            "output_min": 4,
            "output_max": 20
        }
    }
    
    return jsonify({
        "ok": True,
        "examples": examples
    })