CREATE TABLE product(id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL);
CREATE TABLE listing(
 id INTEGER PRIMARY KEY, product INTEGER NOT NULL REFERENCES product,
 market TEXT NOT NULL, sku TEXT NOT NULL, UNIQUE(market,sku)
);
CREATE TABLE receipt(
 id INTEGER PRIMARY KEY, day TEXT NOT NULL, product INTEGER NOT NULL REFERENCES product,
 qty INTEGER NOT NULL CHECK(qty>0), price INTEGER NOT NULL CHECK(price>=0)
);
CREATE TABLE sale(
 id INTEGER PRIMARY KEY, day TEXT NOT NULL, listing INTEGER NOT NULL REFERENCES listing,
 qty INTEGER NOT NULL CHECK(qty>0), price INTEGER NOT NULL CHECK(price>=0)
);
CREATE TABLE expense(
 sale INTEGER REFERENCES sale, kind TEXT CHECK(kind IN ('commission','shipping','ads')),
 amount INTEGER NOT NULL CHECK(amount>=0), PRIMARY KEY(sale,kind)
);
CREATE TABLE allocation(
 sale INTEGER REFERENCES sale, receipt INTEGER REFERENCES receipt,
 qty INTEGER NOT NULL CHECK(qty>0), PRIMARY KEY(sale,receipt)
);
CREATE INDEX sale_date ON sale(day,id);
CREATE INDEX receipt_date ON receipt(day,id);
CREATE INDEX allocated_lot ON allocation(receipt);
