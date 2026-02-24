from flask import (
    Blueprint, flash, g, redirect, render_template, request, url_for, current_app, session
)
from werkzeug.exceptions import abort
from werkzeug.utils import secure_filename
import os
import re
from decimal import Decimal
from PIL import Image

from bookstore.auth import login_required, editor_login_required
from bookstore.db import get_db
import math

bp = Blueprint('book', __name__)

pattern = r'\d{4}'
ALLOWED_MINE_TYPE = {'image/jpg', 'image/png', 'image/jpeg'}

# add categories to app


@bp.route('/', methods=['GET', 'POST'])
def index():
    # pagination
    page = request.args.get('page', 1, type=int)
    search = request.args.get('search', '', type=str)
    category = request.args.get('category', '', type=str)
    per_page = 4
    offset = (page - 1) * per_page

    db = get_db()
    if search:
        total_books = db.execute(
            "SELECT COUNT(*) FROM book_detail WHERE title LIKE ?", (f'%{search}%',)).fetchone()[0]
        books = db.execute(
            'SELECT id,title,price,image FROM book WHERE title LIKE ? AND deleted=0 LIMIT ? OFFSET ?', (f'%{search}%', per_page, offset)).fetchall()
    elif category:
        total_books = db.execute(
            "SELECT COUNT(*) FROM book_detail WHERE category LIKE ?", (f'%{category}%',)).fetchone()[0]
        books = db.execute(
            'SELECT id,title,price,image FROM book_detail WHERE category LIKE ? LIMIT ? OFFSET ?', (f'%{category}%', per_page, offset)).fetchall()
    else:
        total_books = db.execute(
            "SELECT COUNT(*) FROM book_detail").fetchone()[0]
        books = db.execute(
            'SELECT id,title,price,image FROM book WHERE deleted=0 LIMIT ? OFFSET ?', (per_page, offset)).fetchall()
    total_pages = math.ceil(total_books/per_page)
    return render_template('book/index.html', books=books, page=page, total_pages=total_pages, search=search, category=category)


@bp.route('/category', methods=['POST'])
@login_required
def category():
    if request.method == 'POST':
        new_category = request.form.get('category')
        db = get_db()
        error = None
        if not new_category:
            error = 'you cannot add an empty category'
        if error is None:
            try:
                db.execute(
                    "INSERT INTO category (category) values(?)", (new_category,))
                db.commit()
            except db.IntegrityError:
                error = 'category already exists'
            else:
                return redirect(url_for('book.create'))
        flash(error)


# resize image
def image_resize(image, size=(500, 500)):
    img = Image.open(image)
    img.thumbnail(size)
    image_name = secure_filename(image.filename)
    img.save(os.path.join(
        os.getcwd(), current_app.import_name, 'static', 'uploads', image_name))
    return image_name


@bp.route('/create', methods=['GET', 'POST'])
@editor_login_required
def create():
    db = get_db()
    if request.method == 'POST':
        data = {
            'title': request.form['title'].strip(),
            'author': request.form.get('author'),
            'category': request.form.getlist('category[]'),
            'isbn': request.form['isbn'].strip(),
            'published_year': request.form['published_year'].strip(),
            'price': request.form['price'].strip(),
            'image': request.files['image']

        }
        print(data)
        error = None

        image = data['image']
        for d in data:
            if data[d] is None:
                error = f'{d} cannot be empty'
        if not re.search(pattern, data['published_year']):
            error = 'invalid year format'
        try:
            if image.mimetype not in ALLOWED_MINE_TYPE:
                error = 'invalid file type'
            print(type(data['price']))
            data['price'] = float(data['price'])
            print(type(data['price']))
        except Exception:
            error = 'price must be digits'

        if error is not None:
            flash(error)
        else:
            image_name = image_resize(image)
        #     print(data)
            try:
                cursor = db.cursor()
                cursor.execute("""
                                    INSERT INTO book (title,author, isbn,published_year, price, image,by) VALUES ( ?, ?, ?, ?, ?,?,?)
                """, (data['title'], data['author'], data['isbn'],
                      data['published_year'], data['price'], image_name, session['user_id']))

                book_id = cursor.lastrowid
                for c in data['category']:
                    cursor.execute(
                        "INSERT INTO categorized (category_id,book_id) VALUES(?,?)", (c, book_id))
                db.commit()
            except Exception as e:
                print('error: ', e)
                db.rollback()
            else:
                return redirect(url_for('book.create'))

    category = db.execute('select * from category').fetchall()
    return render_template('book/create_book.html', category=category)


# detail view
@bp.route('/detail/<int:id>')
def detail(id):
    book = 'No book'
    db = get_db()
    try:
        book = db.execute("""
            SELECT * FROM book_detail WHERE id=?
""", (id,)).fetchone()
    except Exception as e:
        print('error: ', e)
    return render_template('book/detail.html', book=book)


@bp.route('/update', methods=['POST', 'GET'])
@editor_login_required
def update():
    db = get_db()
    if request.method == 'POST':
        error = None
        if id := request.form['id']:
            title = request.form['title']
            try:
                price = float(request.form['price'])
            except ValueError:
                error = 'price must be number(s)'
        if error is None:
            try:
                db.execute('''UPDATE book SET title = ?, price = ? WHERE id=?''',
                           (title, price, id,))
                db.commit()
            except Exception as e:
                db.rollback()
            return redirect(url_for('book.update', message=f'update successful'))
    books = db.execute(
        'SELECT id,title,by FROM book WHERE deleted=0').fetchall()
    return render_template('book/update_book.html', books=books, updated_book=request.args.get('message'), delete_message=request.args.get('delete_message'))


@bp.route('/delete', methods=['POST'])
@editor_login_required
def delete():
    db = get_db()
    if request.method == 'POST':
        if id := request.form.get('id'):
            title = request.form.get('title')

            db.execute(f"DELETE FROM book_detail WHERE id=?", (id,))
            db.commit()
        return redirect(url_for('book.update', delete_message=f"{title} was successfully deleted"))
