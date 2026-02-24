
DROP TABLE IF EXISTS user;
DROP TABLE IF EXISTS book;
DROP TABLE IF EXISTS author;
DROP TABLE IF EXISTS category;
DROP TABLE IF EXISTS cart;
DROP TABLE IF EXISTS role;
DROP TABLE IF EXISTS categorized;
DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS order_items;
DROP VIEW IF EXISTS book_detail;

CREATE TABLE role(
  id integer PRIMARY KEY AUTOINCREMENT,
  role TEXT NOT NULL
);



CREATE TABLE user (
  id TEXT PRIMARY KEY,
  username TEXT UNIQUE NOT NULL, 
  email TEXT UNIQUE NOT NULL, 
  password TEXT NOT NULL,
  role TEXT NOT NULL DEFAULT 'user' CHECK ("role" IN ('admin','staff','user'))
);


CREATE TABLE category(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    category TEXT UNIQUE NOT NULL
);

CREATE TABLE book (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  title TEXT NOT NULL,
  author,
  isbn TEXT UNIQUE NOT NULL,
  published_year INTEGER NOT NULL, 
  created TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  image TEXT NOT NULL,
  price NuMERIC NOT NULL,
  by TEXT,
  deleted INTEGER NOT NULL DEFAULT 0 CHECK(deleted IN(0,1)),
  FOREIGN KEY (by) REFERENCES user (id) ON DELETE SET NULL 
);


CREATE TABLE categorized(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  book_id INTEGER,
  category_id INTEGER,
  FOREIGN KEY (book_id) REFERENCES book(id),
  FOREIGN KEY (category_id) REFERENCES category(id)
);


CREATE TABLE cart(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  bOOK_id INTEGER NOT NULL,
  user_id TEXT NOT NULL,
  quantity INTEGER NOT NULL DEFAULT 1,
  UNIQUE (user_id,book_id),
  FOREIGN KEY (book_id) REFERENCES book(id),
  FOREIGN KEY (user_id) REFERENCES user(id)
);

CREATE TABLE orderS(
  id INTEGER PRIMARY KEY,
  user_id TEXT,
  name NOT NULL,
  address TEXT NOT NULL,
  total_price NuMERIC NOT NULL,
  date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  status TEXT NOT NULL DEFAULT 'PENDING',
  FOREIGN KEY (user_id) REFERENCES user(id) ON DELETE SET NULL

);

CREATE TABLE order_items(
  book_id INTEGER,
  order_id INTEGER,
  unit_price NuMERIC,
  quantity INTEGER NOT NULL,
  FOREIGN KEY (book_id) REFERENCES book(id),
  FOREIGN KEY (order_id) REFERENCES orders(id)
);

CREATE VIEW book_detail AS
  SELECT book.id,title,author,published_year,isbn,image,price,created,GROUP_CONCAT(category,', ') AS category FROM book
  JOIN categorized ON book.id=categorized.book_id
  JOIN category ON categorized.category_id=category.id
  GROUP BY book.id;

CREATE TRIGGER delete_book
INSTEAD OF DELETE ON book_detail
BEGIN
UPDATE book SET deleted=1 
WHERE id=OLD.id;
END;


 CREATE TRIGGER delete_zero_value
 AFTER UPDATE OF quantity ON cart
 FOR EACH ROW
 WHEN NEW.quantity <= 1
 BEGIN
 DELETE FROM cart where id=NEW.id;
 END;  

 

CREATE INDEX idx_user ON user(username);
CREATE INDEX idx_user_email ON user(email);
CREATE INDEX idx_user_id ON user(id);
CREATE INDEX idx_book ON book(title);
CREATE INDEX idx_book_id ON book(id);





