import os
from flask import Flask, session
from flask_session import Session
from . import db, auth, book, cart, dashboard
from flask_wtf.csrf import CSRFProtect
from dotenv import load_dotenv
from config import Config

csrf = CSRFProtect()

# application factory


def create_app(test_config=None):
    # create and configure the app
    app = Flask(__name__, instance_relative_config=True)
    # creating sessions in flask
    app.config['SESSION_PERMANENT'] = False
    app.config['SESSION_TYPE'] = 'filesystem'
    Session(app)

    app.config['UPLOAD_FOLDER'] = './static/uploads'

    app.config.from_mapping(

        DATABASE=os.path.join(app.instance_path, 'bookstore.sqlite'),
    )

    app.config.from_object(Config)

    # ensure the instance folder exists
    try:
        os.makedirs(app.instance_path)
    except OSError:
        pass

    # initialize db
    db.init_app(app)

    @app.context_processor
    def inject_categories_and_cart():
        conn = db.get_db()
        categories = conn.execute("SELECT category FROM category").fetchall()

        total_cart_items = conn.execute(
            "SELECT SUM(quantity) FROM cart WHERE user_id=?", (session.get('user_id'),)).fetchone()[0]
        if session_cart := session.get('cart', {}):
            total_cart_items = sum(
                (item_quantity for item_quantity in session_cart.values()))

        return {'categories': categories, 'total_cart_items': total_cart_items}

    # register blueprint
    app.register_blueprint(auth.bp)
    app.register_blueprint(dashboard.bp)
    app.register_blueprint(book.bp)
    app.register_blueprint(cart.bp)
    app.add_url_rule('/', endpoint='index')

    csrf.init_app(app)

    return app
