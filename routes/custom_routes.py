from flask import Blueprint, render_template

custom_bp = Blueprint('custom', __name__)

@custom_bp.route("/custom")
def custom_blocks():
    """自定义单元块界面"""
    return render_template("custom_blocks.html")