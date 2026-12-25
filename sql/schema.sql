CREATE TABLE branches (branch TEXT PRIMARY KEY, name TEXT NOT NULL, city TEXT NOT NULL);
CREATE TABLE products (sku TEXT PRIMARY KEY, product TEXT NOT NULL, price INTEGER NOT NULL);
CREATE TABLE targets (month TEXT, branch TEXT REFERENCES branches, target INTEGER NOT NULL, PRIMARY KEY (month, branch));
CREATE TABLE finance_recap (month TEXT PRIMARY KEY, net_sales INTEGER NOT NULL);
CREATE TABLE sales (
    month      TEXT    NOT NULL,
    order_id   TEXT    NOT NULL,
    line_no    INTEGER NOT NULL,
    order_time TEXT    NOT NULL,
    branch     TEXT    NOT NULL REFERENCES branches,
    sku        TEXT    NOT NULL REFERENCES products,
    quantity   INTEGER NOT NULL CHECK (quantity > 0),
    price      INTEGER NOT NULL CHECK (price > 0),
    discount   INTEGER NOT NULL CHECK (discount >= 0),
    net_sales  INTEGER NOT NULL CHECK (net_sales = quantity * price - discount),
    payment    TEXT    NOT NULL,
    PRIMARY KEY (order_id, line_no)
);
