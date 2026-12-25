"""Single shared SQLite ledger; amounts are integer microdollars."""
import sqlite3

def connect(path):
    db = sqlite3.connect(path, isolation_level=None, timeout=30)
    db.executescript("""
    CREATE TABLE IF NOT EXISTS budgets (scope TEXT PRIMARY KEY, ceiling INTEGER NOT NULL CHECK(ceiling>=0));
    CREATE TABLE IF NOT EXISTS reservations (id TEXT PRIMARY KEY, scope TEXT NOT NULL, estimate INTEGER NOT NULL, actual INTEGER, state TEXT NOT NULL);
    """)
    return db

def amount(n):
    if type(n) is not int or n < 0:
        raise ValueError("expected nonnegative integer microdollars")
    return n

def reserve(db, key, scope, estimate):
    amount(estimate)
    db.execute("BEGIN IMMEDIATE")
    try:
        prior = db.execute("SELECT scope,estimate,state FROM reservations WHERE id=?", (key,)).fetchone()
        if prior:
            if prior[:2] != (scope,estimate):
                raise ValueError("reservation identity conflict")
            db.commit()
            return "existing:" + prior[2]
        budget = db.execute("SELECT ceiling FROM budgets WHERE scope=?", (scope,)).fetchone()
        used = db.execute("SELECT COALESCE(SUM(CASE WHEN state='settled' THEN actual WHEN state='released' THEN 0 ELSE estimate END),0) FROM reservations WHERE scope=?", (scope,)).fetchone()[0]
        if budget is None or used + estimate > budget[0]:
            db.rollback()
            return "denied"
        db.execute("INSERT INTO reservations VALUES (?,?,?,NULL,'reserved')",(key,scope,estimate))
        db.commit()
        return "reserved"
    except BaseException:
        db.rollback()
        raise

def settle(db,key,actual):
    amount(actual)
    db.execute("BEGIN IMMEDIATE")
    try:
        row=db.execute("SELECT state,actual FROM reservations WHERE id=?",(key,)).fetchone()
        if row is None or row[0] not in ("reserved","executing","uncertain","settled"):
            raise ValueError("invalid settlement")
        if row[0]=="settled" and row[1]!=actual:
            raise ValueError("conflicting settlement")
        db.execute("UPDATE reservations SET state='settled',actual=? WHERE id=?",(actual,key))
        db.commit()
    except BaseException:
        db.rollback()
        raise

def uncertain(db,key):
    db.execute("UPDATE reservations SET state='uncertain' WHERE id=? AND state IN ('reserved','executing')",(key,))

def claim(db,key):
    """Exactly one caller may claim a reserved request; never retry uncertain work."""
    return db.execute("UPDATE reservations SET state='executing' WHERE id=? AND state='reserved'",(key,)).rowcount == 1

def release(db,key):
    """Release only a reservation that has not been claimed for execution."""
    return db.execute("UPDATE reservations SET state='released' WHERE id=? AND state='reserved'",(key,)).rowcount == 1
