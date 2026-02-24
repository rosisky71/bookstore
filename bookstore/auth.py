# blueprint is used to group related views
import functools
import re
import uuid
from flask import (
    jsonify, Blueprint, flash, g, redirect, render_template, request, session, url_for, abort
)
from werkzeug.security import check_password_hash, generate_password_hash
from urllib.parse import urlparse, urljoin

from bookstore.db import get_db
pattern = r"^[a-z0-9!#$%&'*+/=?^_`{|}~-]+(?:\.[a-z0-9!#$%&'*+/=?^_`{|}~-]+)*@(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z0-9](?:[a-z0-9-]*[a-z0-9])?$"
# re.match(pattern, 'hello@uibakery.io.') # Returns None
# # re.match(pattern, 'hello@192.168.0.1') # Returns <re.Match object; span=(0, 17), match='hello@192.168.0.1'>
# RFC 5

bp = Blueprint('auth', __name__, url_prefix='/auth')


@bp.route('/register', methods=('GET', 'POST'))
def register():
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        password = request.form['password']
        confirmPassword = request.form['confirmPassword']
        db = get_db()
        error = None

        if not username:
            error = 'Username is required.'
        elif not email:
            error = 'email is required.'
        elif not re.match(pattern, email):
            error = 'invalid email'
        elif not password:
            error = 'Password is required.'
        elif password != confirmPassword:
            error = 'password mismatch'

        if error is None:
            try:
                db.execute(
                    "INSERT INTO user (id,username,email, password) VALUES (?, ?,?,?)", (str(
                        uuid.uuid4()), username, email, generate_password_hash(password)),
                )
                db.commit()
            except db.IntegrityError:
                error = f"User {username} is already registered."
            else:
                return redirect(url_for("auth.login"))

        flash(error)
    return render_template('auth/register.html')


# login view

@bp.route('/login', methods=('GET', 'POST'))
def login():
    if request.method == 'POST':

        useremail = request.form['useremail']
        password = request.form['password']
        next = request.form.get('next')
        db = get_db()
        error = None
        user = db.execute(
            'SELECT * FROM user WHERE username=? or email=?', (useremail, useremail)).fetchone()

        if user is None:
            error = 'Incorrect username or email'
            # print('result is', check_password_hash(user['password'], password))
        elif not check_password_hash(user['password'], password):
            error = 'Incorrect password.'

        if error is None:
            # merge session and user cart on login
            session_cart = session.pop('cart', {})
            checkout = session.pop('checkout', {})

            session.clear()
            session['user_id'] = user['id']
            if session_cart:
                for item_id, quantity in session_cart.items():
                    item_id = int(item_id)
                    try:
                        db.execute(
                            """
                                INSERT INTO cart (user_id,book_id,quantity)
                                VALUES(?,?,?)
                                ON CONFLICT (user_id,book_id)
                                DO UPDATE SET quantity = quantity + excluded.quantity
                            """, (session['user_id'], item_id, quantity,)
                        )
                        db.commit()
                    except Exception as e:
                        print('cart cannot be merged: ', e)
            # maintain checkout state on login
            if checkout:
                session['checkout'] = checkout
            return redirect(next) if next and is_safe_url(next) else redirect(url_for('index'))

            # try:
            #     return redirect(next or url_for('book.index'))
            # except Exception as e:
            #     return 'could not redirect ', e

        flash(error)
    return render_template('auth/login.html', next=request.args.get('next'))

# # this will run before any request and last the lifetime of the session


@bp.before_app_request
def load_logged_in_user():
    user_id = session.get('user_id')

    if user_id is None:
        g.user = None
    else:
        g.user = get_db().execute(
            'SELECT * FROM user WHERE id = ?', (user_id,)
        ).fetchone()


# logout view
@bp.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

# creating a login required decorator


def login_required(view):
    @functools.wraps(view)
    def wrapped_view(**kwargs):
        if g.user is None:
            return redirect(url_for('auth.login'))

        return view(**kwargs)

    return wrapped_view

# decorator for admin and staff only


def editor_login_required(view):
    @functools.wraps(view)
    def wrapped_view(**kwargs):
        if g.user['role'] not in ('admin', 'staff'):
            return redirect(url_for('book.index'))

        return view(**kwargs)

    return wrapped_view

# check if url is safe


def is_safe_url(target):
    ref_url = urlparse(request.host_url)
    test_url = urlparse(urljoin(request.host_url, target))
    return test_url.scheme in ('http', 'https') and ref_url.netloc == test_url.netloc


@bp.route('/delete-account', methods=['POST'])
@login_required
def delete_account():
    user_id = session.get('user_id')
    if not user_id:
        abort(401, 'unauthorized access')
    db = get_db()
    try:
        db.execute("DELETE FROM user WHERE id=?", (user_id,))
        db.commit()
    except Exception as e:
        db.rollback()
    return redirect(url_for('index'))
