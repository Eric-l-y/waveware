OPS = {
    ">": lambda left, right: left > right,
    ">=": lambda left, right: left >= right,
    "<": lambda left, right: left < right,
    "<=": lambda left, right: left <= right,
    "==": lambda left, right: left == right,
    "!=": lambda left, right: left != right,
}


def as_bool(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    text = str(value).strip().lower()
    return text in ("1", "true", "on", "yes", "开")


def _same(left, right, op):
    if isinstance(left, bool) or isinstance(right, bool):
        return op(bool(left), as_bool(right))
    return op(float(left), float(right))


def condition_met(rule, image):
    cond = rule.get("when") or {}
    point = image.get(cond.get("signal"))
    if not point or not point.get("ok"):
        return False
    op = OPS.get(cond.get("op"))
    if op is None or point.get("value") is None:
        return False
    try:
        return _same(point["value"], cond.get("value"), op)
    except (TypeError, ValueError):
        return False


def apply_rules(rules, image):
    """同级规则里，靠后的覆盖靠前的。安全规则在普通规则之后执行，因此盖过普通动作和电源设定。"""
    normal = []
    safety = []
    for rule in rules or []:
        if not rule.get("enabled", True):
            continue
        if rule.get("level") == "safety":
            safety.append(rule)
        else:
            normal.append(rule)
    desired = {}
    for rule in normal + safety:
        if not condition_met(rule, image):
            continue
        for action in rule.get("actions") or []:
            name = action.get("signal")
            if name:
                desired[name] = action.get("value")
    return desired
