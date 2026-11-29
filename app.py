from flask import Flask, render_template
from modules.channel_manager import load_config
from routes.ao_routes import ao_bp
from routes.ai_routes import ai_bp
from routes.do_routes import do_bp
from routes.di_routes import di_bp
from routes.pid_routes import pid_bp

app = Flask(__name__)
app.register_blueprint(ao_bp)
app.register_blueprint(ai_bp)
app.register_blueprint(do_bp)
app.register_blueprint(di_bp)
app.register_blueprint(pid_bp)


@app.route('/')
def index():
    cfg = load_config()
    return render_template('index.html', devices=cfg["devices"], pid=cfg["pid"])


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=False)
