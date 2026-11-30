from flask import Flask, render_template

from routes.ai_routes import ai_bp
from routes.ao_routes import ao_bp
from routes.auto_routes import auto_bp
from routes.channel_routes import channel_bp
from routes.di_routes import di_bp
from routes.do_routes import do_bp
from routes.logic_routes import logic_bp
from routes.pid_routes import pid_bp
from routes.signal_routes import signal_bp
from routes.custom_routes import custom_bp
from routes.calc_routes import calc_bp

app = Flask(__name__)
app.register_blueprint(channel_bp)
app.register_blueprint(signal_bp)
app.register_blueprint(logic_bp)
app.register_blueprint(auto_bp)
app.register_blueprint(ao_bp)
app.register_blueprint(ai_bp)
app.register_blueprint(do_bp)
app.register_blueprint(di_bp)
app.register_blueprint(pid_bp)
app.register_blueprint(custom_bp)
app.register_blueprint(calc_bp)


@app.route("/")
def index():
    return render_template("index.html")


if __name__ == "__main__":
    from services.auto_control_with_calc import start_runtime
    start_runtime()
    app.run(host="0.0.0.0", port=5000, debug=False)
