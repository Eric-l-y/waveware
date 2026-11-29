from flask import Blueprint

from routes.channel_routes import api_channel_test

do_bp = Blueprint("do", __name__)


@do_bp.route("/api/do/<dev_id>", methods=["POST"])
def api_do(dev_id):
    return api_channel_test("do", dev_id)
