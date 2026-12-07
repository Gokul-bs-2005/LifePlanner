import os
from flask import Flask, jsonify
from config import config_by_name
from models import db
from routes import get_csrf_token
from routes.auth import auth_bp
from routes.main import main_bp
from routes.chat_api import chat_bp
from routes.planner_api import planner_bp
from routes.tasks_api import tasks_bp
from routes.calendar_api import calendar_bp
from routes.life_api import life_bp
from routes.files_api import files_bp
from services.seed_service import seed_demo_data


def create_app(config_name: str = None) -> Flask:
    env_name = config_name or os.environ.get("FLASK_ENV", "development")
    cfg = config_by_name.get(env_name, config_by_name["development"])

    app = Flask(__name__)
    app.config.from_object(cfg)

    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    db.init_app(app)

    @app.context_processor
    def inject_csrf():
        return {"csrf_token": get_csrf_token()}

    # Register Blueprints
    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(chat_bp)
    app.register_blueprint(planner_bp)
    app.register_blueprint(tasks_bp)
    app.register_blueprint(calendar_bp)
    app.register_blueprint(life_bp)
    app.register_blueprint(files_bp)

    @app.errorhandler(413)
    def file_too_large(_err):
        return jsonify({"error": "File exceeds maximum allowed upload size."}), 413

    @app.errorhandler(404)
    def not_found(_err):
        return jsonify({"error": "Resource not found."}), 404

    with app.app_context():
        db.create_all()
        if not app.config.get("TESTING"):
            seed_demo_data()

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", 5000)), debug=app.config.get("DEBUG", True))
