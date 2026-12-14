
from flask import Flask
from config import Config
from .extensions import db, migrate, login_manager, mail


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    mail.init_app(app)

    login_manager.login_view = "main.login"
    login_manager.login_message = "Войдите, чтобы открыть эту страницу."

    # Загружаем все модели до регистрации маршрутов
    from . import models
    from . import finance_models

    # Подключаем маршруты
    from .routes import main_bp
    app.register_blueprint(main_bp)

    return app
