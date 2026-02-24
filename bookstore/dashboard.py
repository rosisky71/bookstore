
from flask import Blueprint, render_template, redirect, url_for, session, request, abort, flash, g, Response, stream_with_context
from .auth import login_required, editor_login_required
from .db import get_db
import csv
import math
from werkzeug.security import check_password_hash, generate_password_hash


bp = Blueprint('dashboard', __name__, url_prefix='/dashboard')


@bp.route('/')
@login_required
def dashboard():
    user_id = session['user_id']
    db = get_db()
    total_orders = db.execute("SELECT COUNT(*) FROM orders WHERE user_id=? ",
                              (user_id,)).fetchone()[0]
    pending = db.execute("SELECT COUNT(*) FROM orders WHERE user_id=? AND status != 'delivered'",
                         (user_id,)).fetchone()[0]
    print(pending, ' is pending')

    return render_template('dashboard/dashboard.html', total_orders=total_orders, pending=pending)


@bp.route('/orders')
def orders():
    db = get_db()
    if user_id := session['user_id']:
        orders = db.execute("""
                        SELECT id,status, total_price as total, date,COUNT(order_id) AS items
                            FROM orders
                            JOIN order_items ON orders.id=order_items.order_id
                            WHERE user_id=?
                            GROUP BY id
""",
                            (user_id,)).fetchall()
        print([dict(items) for items in orders])
    return render_template('dashboard/orders.html', orders=orders, message=request.args.get('message'))


@bp.route('/settings')
def settings():
    return render_template('dashboard/settings.html')


@bp.route('/change-password', methods=['GET', 'POST'])
@login_required
def change_password():
    if request.method == 'POST':
        old_password = request.form.get('old_password')
        new_password = request.form.get('new_password')
        confirm_password = request.form.get('confirm_password')
        error = None
        user_id = session.get('user_id')
        if not user_id:
            abort(404, 'unauthorized access')
        if not old_password:
            error = 'old password is required'
        if not new_password:
            error = 'New password id required'
        elif new_password != confirm_password:
            error = 'password mismatch'
        db = get_db()
        password = db.execute(
            "SELECT password FROM user WHERE id=?", (user_id,)).fetchone()[0]

        if not check_password_hash(password, old_password):
            error = 'Invalid Password'

        if error is None:
            try:
                db.execute("UPDATE user SET password=? WHERE id=?",
                           (generate_password_hash(new_password), user_id,))
                db.commit()
            except Exception as e:
                error = 'password change was unsuccessful'
                db.rollback()
            else:
                return redirect(url_for('dashboard.dashboard', message='password was successfully changed'))
        flash(error)

    return render_template('dashboard/change_password.html')


@bp.route('/manage-orders')
@editor_login_required
def manage_orders():
    page = request.args.get('page', 1, type=int)
    search = request.args.get('search')
    per_page = 10
    offset = (page - 1) * per_page
    db = get_db()
    if search:
        total_items = db.execute(
            "SELECT COUNT(*) FROM orders WHERE (id=? OR email=?) AND status!='delivered'", (search, search,)).fetchone()[0]
        orders = db.execute(
            "SELECT id,status FROM orders WHERE id=? OR email=? AND status!='delivered' LIMIT ? OFFSET ?", (search, search, per_page,  offset,)).fetchall()
    else:
        total_items = db.execute(
            "SELECT COUNT(*) FROM orders WHERE status!='delivered'").fetchone()[0]
        orders = db.execute(
            "SELECT id,status FROM orders WHERE status!='delivered' LIMIT ? OFFSET ?", (per_page, offset,)).fetchall()
    total_pages = math.ceil(total_items/per_page)
    return render_template('dashboard/manage_orders.html', orders=orders, page=page, total_pages=total_pages, search=search)


@bp.route('/update-order-status/<int:id>', methods=['GET', 'POST'])
@editor_login_required
def update_order_status(id):
    db = get_db()
    if request.method == 'POST':
        order_status = request.form.get('order_status').strip()
        if order_status:
            db.execute("UPDATE orders SET status=? WHERE id=?",
                       (order_status, id,))
            db.commit()
            return redirect(url_for('dashboard.manage_orders'))

    order_items = db.execute("""
                SELECT id as bid,title,quantity,unit_price AS price FROM book
                            JOIN order_items ON book.id=order_items.book_id
                            WHERE order_id=?
""", (id,)).fetchall()
    order_info = db.execute("""
                SELECT name,email,address,status FROM orders
                            WHERE id=?
    """, (id,)).fetchone()
    return render_template('dashboard/update_order_status.html', order_items=order_items, order_info=order_info, order_id=id)


@bp.route('/manage-user-role', methods=['GET', 'POST'])
@login_required
def manage_user_role():
    if g.user['role'] != 'admin':
        abort(400, 'Unauthorized access')
    user = None
    db = get_db()
    if request.method == 'POST':
        roles = ['admin', 'staff', 'user']
        id = request.form.get('id').strip()
        role = request.form.get('role').strip().lower()
        print(f'the user role id {role} and id is {id}')
        if role in roles:
            try:
                db.execute("UPDATE user SET role=? WHERE id=?", (role, id))
                db.commit()
            except Exception as e:
                print(e)

                db.rollback()

    search_user = request.args.get('search_user')
    if search_user:
        search_user = search_user.strip().lower()

        user = db.execute(
            "SELECT id,username,email,role FROM user WHERE username=? OR email=? ", (search_user, search_user,)).fetchone()
        print(user)
    return render_template('dashboard/manage_user_role.html', search_user=search_user, user=user)


@bp.route("/export/orders")
@editor_login_required
def export_orders():
    def generate():
        db = get_db()
        cursor = db.execute(
            "SELECT id, 'user', total_price AS total, date FROM orders")
        writer = csv.writer(Echo())
        yield writer.writerow(["id", "user", "total", "date"])

        for row in cursor:
            print(row)
            yield writer.writerow(row)

    return Response(
        stream_with_context(generate()),
        mimetype="text/csv",
        headers={
            "Content-Disposition": "attachment; filename=orders.csv"
        }
    )

# acts as a csv object/file


class Echo:
    def write(self, value):
        return value
