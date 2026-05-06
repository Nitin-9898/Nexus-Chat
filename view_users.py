import sqlite3
import os

DB_NAME = "chat.db"

def view_users():
    if not os.path.exists(DB_NAME):
        print(f"Database {DB_NAME} not found!")
        return

    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    
    print("\n" + "="*80)
    print(f"{'ID':<4} | {'Username':<15} | {'Role':<12} | {'Verified':<8} | {'Banned':<6} | {'Password Hash (Securely Hidden Text)'}")
    print("-" * 80)
    
    try:
        c.execute('SELECT * FROM users')
        rows = c.fetchall()
        for row in rows:
            print(f"{row['id']:<4} | {row['username']:<15} | {row['role']:<12} | {row['is_verified']:<8} | {row['is_banned']:<6} | {row['password_hash'][:40]}...")
        
        print("-" * 80)
        print(f"Total Users: {len(rows)}")
    except Exception as e:
        print(f"Error: {e}")
    finally:
        conn.close()

if __name__ == "__main__":
    view_users()
    print("\nNOTE: Passwords are encrypted (hashed) for security.")
    print("In a professional app, you never store or view raw passwords.")
    print("="*80 + "\n")
