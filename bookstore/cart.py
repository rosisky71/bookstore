from flask import jsonify, session, Blueprint, redirect, render_template, request, g, url_for, abort
from .db import get_db
from .auth import login_required

from decimal import Decimal
bp = Blueprint('cart', __name__, url_prefix='/cart')


@bp.route('/')
def cart():
    user_id = session.get('user_id')
    session_cart = session.get('cart')
    subtotal = 0
    if user_cart := get_user_cart_db(user_id):
        cart, subtotal = user_cart
    elif session_cart:
        cart, subtotal = session_cart_items()
    else:
        cart = None
    return render_template('cart/cart.html', cart=cart, subtotal=subtotal)


@bp.route('/add', methods=['POST'])
def add_update_cart():
    user_id = session.get('user_id')
    item_id = int(request.form.get('id'))
    quantity = int(request.form.get('quantity')) or 1
    print('quantity is :', quantity, ' book id is ', item_id)
    if user_id:
        add_update_user_cart(user_id, item_id, quantity)
    else:
        cart = session.get('cart', {})

        print(cart)
        if item_id not in cart:
            cart[item_id] = 0

        cart[item_id] += quantity
        session['cart'] = cart
    return jsonify({'message': 'Item added to cart successfully'})

    # return redirect(url_for('cart.cart'))


@bp.route('/remove', methods=['POST'])
def remove_item():
    user_id = session.get('user_id')
    item_id = int(request.form.get('bid'))

    if user_id:
        if user_cart := get_user_cart_db(user_id):
            try:
                db = get_db()
                db.execute("DELETE FROM cart WHERE user_id=? AND book_id=?",
                           (user_id, item_id,))
                db.commit()
            except Exception as e:
                db.rollback()
                print('error: ', e)
    else:
        session_cart = session.get('cart', {})
        try:
            session_cart.pop(item_id)
        except Exception as e:
            print('error for cart: ', e)
    return redirect(url_for('cart.cart'))

# reduce item quantity


@bp.route('/reduce-item', methods=['POST'])
def reduce_item():
    item_id = int(request.form.get('id'))
    quantity = int(request.form.get('quantity'))
    user_id = session.get('user_id')
    if user_id:
        db = get_db()
        try:
            db.execute("UPDATE cart SET quantity=quantity-? WHERE user_id=? AND book_id=?",
                       (quantity, user_id, item_id,))
            db.commit()
        except Exception as e:
            db.rollback()
            print('error: ', e)
    else:
        session_cart = session.get('cart')
        if item_id in session_cart and session_cart[item_id] > 1:
            session['cart'][item_id] -= quantity
        else:
            session['cart'].pop(item_id)

    # return redirect(url_for('cart.cart'))
    return jsonify({'message': 'Item quantity updated successfully'})


# clear cart
@bp.route('/clear', methods=['POST'])
def clear_cart():

    user_id = session.get('user_id')
    if get_user_cart_db(user_id):
        try:
            db = get_db()
            db.execute("DELETE FROM cart WHERE user_id=?", (user_id,))
            db.commit()
        except Exception as e:
            db.rollback()
            print('error: ', e)
    else:
        session.pop('cart', {})
    return redirect(url_for('cart.cart'))

# buy now


@bp.route('/buy-now/<int:id>')
def buy_now(id):
    item_id = id
    item_id = int(item_id) if item_id else None
    # quantity = int(request.form.get('quantity'))
    quantity = 1
    if not item_id or not quantity:
        abort(404, 'Invalid Request')
    db = get_db()
    # confirm item exists in database
    book = db.execute(
        """SELECT title,price FROM book_detail WHERE id=?""", (item_id,)).fetchone()
    if book:
        check_out = session.get('checkout', {})
        print(book['title'], ' is the title')
        price = Decimal(str(book['price']))
        check_out = {
            'bid': item_id,
            'title': book['title'],
            'price': price,
            'quantity': quantity,
            'amount': price * quantity
        }
        session['checkout'] = check_out

        return redirect(url_for('cart.check_out', type='buy_now'))


@bp.route('/checkout', methods=['GET', 'POST'])
def check_out():
    type = request.args.get('type')
    if 'user_id' not in session:
        return redirect(url_for('auth.login', next=request.url))
    buy_now = session.get('checkout')
    if 'checkout' in session and type == 'buy_now':
        items = buy_now
        subtotal = items['amount']
        items = [items]
    else:
        if cart := get_user_cart_db(session['user_id']):
            items = cart[0]
            subtotal = cart[1]
        else:
            abort(400, 'invalid requrest')

    tax = (subtotal * Decimal('0.07')).quantize(Decimal('0.00'))
    total = float(subtotal + tax)
    session['checkouts'] = [items, subtotal, tax, total]
    return render_template('cart/checkout.html', items=items, subtotal=subtotal, tax=tax, total=total)


@bp.route('/process', methods=['POST'])
def process():
    checkouts = session.get('checkouts')
    if checkouts:
        items, subtotal, tax, total = session.get('checkouts')
        name = request.form.get('name').strip()
        email = request.form.get('email').strip()
        address = request.form.get('address').strip()
        payment = request.form.get('payment').strip()
        print(type(email), 'is ', email, ' , address is ',
              address, ' payment is ', payment)

        db = get_db()
        cursor = db.cursor()
        try:
            cursor.execute("""
        INSERT INTO orders (user_id, name, email, address, total_price)
                           VALUES(?,?,?,?,?)
""", (session['user_id'], name, email, address, float(total),))
            order_id = cursor.lastrowid
            for item in items:
                cursor.execute("""
            INSERT INTO order_items (book_id, order_id, unit_price, quantity)
                               VALUES(?,?,?,?)
""", (item['bid'], order_id, float(item['price']), item['quantity'],))

        except Exception as e:
            db.rollback()
            return f'invalid transaction {e}'
        else:
            if 'checkout' in session:
                session.pop('checkout', {})
            else:
                cursor.execute("DELETE FROM cart WHERE user_id=?",
                               (session['user_id'],))
            db.commit()
            session.pop('checkouts', {})

        return redirect(url_for('cart.order_success', order_id=order_id))
    abort(401, 'invalid request')


@bp.route('/order-success')
def order_success():
    order_id = request.args.get('order_id')
    if order_id:
        return render_template('cart/success.html', order_id=order_id)
    abort(404, 'NO ORDER WAS PLACED')


def add_update_user_cart(user_id, item_id, quantity):
    db = get_db()
    try:
        db.execute(
            """
                INSERT INTO cart (user_id,book_id,quantity)
                VALUES(?,?,?)
                ON CONFLICT (user_id,book_id)
                DO UPDATE SET quantity = quantity + excluded.quantity
            """, (user_id, item_id, quantity,)
        )
        db.commit()
    except Exception as e:
        db.rollback()
        print('item could not be added: ', e)


def get_user_cart_db(user_id):
    db = get_db()
    result = db.execute("""
                    SELECT book_id as bid,quantity,price,(quantity*price) as amount,image,title FROM cart 
                        JOIN book ON cart.book_id=book.id  
                        WHERE (user_id=?)
""",

                        (user_id,)).fetchall()
    user_cart = [dict(row) for row in result] or None
    if user_cart:
        subtotal = sum([Decimal(str(row['amount'])) for row in user_cart])
        return user_cart, subtotal


# session cart product list
def session_cart_items():
    db = get_db()
    items = session.get('cart', {})
    cart_items = []
    if items:
        item_ids = tuple(items.keys())
        query = """
            SELECT id,title,price,image
            FROM book WHERE id IN ({})
        """.format(','.join('?' * len(item_ids)))
        session_cart = db.execute(query, item_ids).fetchall()
        print(session_cart)
        subtotal = Decimal('0.00')
        for item in session_cart:
            item_id = item['id']
            quantity = items[item_id]

            cart_items.append(
                {
                    'bid': item_id,
                    'title': item['title'],

                    'quantity': quantity,
                    'price': item['price'],
                    'image': item['image'],
                    'amount': item['price'] * quantity
                }
            )
        subtotal = sum([Decimal(str(row['amount'])) for row in cart_items])
        # tax = subtotal * Decimal('0.07')
        return cart_items, subtotal


@bp.route('/cart-item-count')
def cart_item_count():
    db = get_db()
    total_cart_items = db.execute(
        "SELECT SUM(quantity) FROM cart WHERE user_id=?", (session.get('user_id'),)).fetchone()[0]
    if session_cart := session.get('cart', {}):
        total_cart_items = sum(
            (item_quantity for item_quantity in session_cart.values()))

    return jsonify({'total_cart_items': total_cart_items or 0, 'success': True})
