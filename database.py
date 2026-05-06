import sqlite3

DB_NAME = "chat.db"

def get_connection():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_connection()
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL COLLATE NOCASE,
            password_hash TEXT NOT NULL,
            role TEXT DEFAULT 'user', -- 'main_admin', 'admin', 'user'
            is_verified BOOLEAN DEFAULT 0,
            is_muted BOOLEAN DEFAULT 0,
            is_banned BOOLEAN DEFAULT 0,
            is_declined BOOLEAN DEFAULT 0
        )
    ''')
    
    try:
        c.execute('ALTER TABLE users ADD COLUMN is_muted BOOLEAN DEFAULT 0')
        c.execute('ALTER TABLE users ADD COLUMN is_banned BOOLEAN DEFAULT 0')
    except sqlite3.OperationalError:
        pass # Columns already exist

    try:
        c.execute('ALTER TABLE users ADD COLUMN is_declined BOOLEAN DEFAULT 0')
    except sqlite3.OperationalError:
        pass

    c.execute('''
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            message TEXT NOT NULL,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')
    
    c.execute('CREATE INDEX IF NOT EXISTS idx_messages_timestamp ON messages(timestamp)')
    
    c.execute('''
        CREATE TABLE IF NOT EXISTS emojis (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            character TEXT UNIQUE NOT NULL
        )
    ''')
    
    try:
        c.execute("ALTER TABLE emojis ADD COLUMN type TEXT DEFAULT 'text'")
    except sqlite3.OperationalError:
        pass
    
    conn.commit()
    conn.close()

def create_user(username, password_hash):
    conn = get_connection()
    c = conn.cursor()
    
    # Check if this is the very first user
    c.execute('SELECT COUNT(*) FROM users')
    count = c.fetchone()[0]
    
    role = 'main_admin' if count == 0 else 'user'
    is_verified = 1 if count == 0 else 0
    
    try:
        c.execute('INSERT INTO users (username, password_hash, role, is_verified, is_muted, is_banned, is_declined) VALUES (?, ?, ?, ?, 0, 0, 0)',
                  (username, password_hash, role, is_verified))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()

def get_user_by_username(username):
    conn = get_connection()
    c = conn.cursor()
    c.execute('SELECT * FROM users WHERE username = ?', (username,))
    user = c.fetchone()
    conn.close()
    return user

def get_user_by_id(user_id):
    conn = get_connection()
    c = conn.cursor()
    c.execute('SELECT * FROM users WHERE id = ?', (user_id,))
    user = c.fetchone()
    conn.close()
    return user

def get_unverified_users():
    conn = get_connection()
    c = conn.cursor()
    c.execute('SELECT id, username FROM users WHERE is_verified = 0 AND is_declined = 0')
    users = c.fetchall()
    conn.close()
    return [dict(u) for u in users]

def verify_user(user_id):
    conn = get_connection()
    c = conn.cursor()
    c.execute('UPDATE users SET is_verified = 1, is_declined = 0 WHERE id = ?', (user_id,))
    conn.commit()
    conn.close()

def decline_user(user_id):
    conn = get_connection()
    c = conn.cursor()
    c.execute('UPDATE users SET is_verified = 0, is_declined = 1 WHERE id = ?', (user_id,))
    conn.commit()
    conn.close()

def reset_verification(user_id):
    conn = get_connection()
    c = conn.cursor()
    c.execute('UPDATE users SET is_verified = 0, is_declined = 0 WHERE id = ?', (user_id,))
    conn.commit()
    conn.close()

def get_all_normal_users():
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT id, username, role FROM users WHERE role = 'user' AND is_verified = 1")
    users = c.fetchall()
    conn.close()
    return [dict(u) for u in users]

def promote_to_admin(user_id):
    conn = get_connection()
    c = conn.cursor()
    c.execute("UPDATE users SET role = 'admin' WHERE id = ? AND role = 'user'", (user_id,))
    conn.commit()
    conn.close()

def add_message(user_id, message):
    conn = get_connection()
    c = conn.cursor()
    c.execute('INSERT INTO messages (user_id, message) VALUES (?, ?)', (user_id, message))
    conn.commit()
    msg_id = c.lastrowid
    
    # Retrieve the message exactly as it exists in DB with username
    c.execute('''
        SELECT m.id, m.message, m.timestamp, u.username, u.role
        FROM messages m
        JOIN users u ON m.user_id = u.id
        WHERE m.id = ?
    ''', (msg_id,))
    new_msg = c.fetchone()
    conn.close()
    return dict(new_msg)

def get_messages(limit=50):
    conn = get_connection()
    c = conn.cursor()
    c.execute('''
        SELECT m.id, m.message, m.timestamp, u.username, u.role
        FROM messages m
        JOIN users u ON m.user_id = u.id
        ORDER BY m.timestamp DESC
        LIMIT ?
    ''', (limit,))
    messages = c.fetchall()
    conn.close()
    # Reverse so oldest logic is first in UI
    return [dict(m) for m in reversed(messages)]

def get_moderation_users():
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT id, username, is_muted, is_banned FROM users WHERE role = 'user'")
    users = c.fetchall()
    conn.close()
    return [dict(u) for u in users]

def update_mute_status(user_id, status):
    conn = get_connection()
    c = conn.cursor()
    c.execute('UPDATE users SET is_muted = ? WHERE id = ?', (status, user_id))
    conn.commit()
    conn.close()

def update_ban_status(user_id, status):
    conn = get_connection()
    c = conn.cursor()
    c.execute('UPDATE users SET is_banned = ? WHERE id = ?', (status, user_id))
    conn.commit()
    conn.close()

def add_emoji(character, type='text'):
    conn = get_connection()
    c = conn.cursor()
    try:
        c.execute('INSERT INTO emojis (character, type) VALUES (?, ?)', (character, type))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()

def get_emojis():
    conn = get_connection()
    c = conn.cursor()
    c.execute('SELECT id, character, type FROM emojis ORDER BY id ASC')
    emojis = c.fetchall()
    conn.close()
    return [dict(e) for e in emojis]

def delete_emoji(emoji_id):
    conn = get_connection()
    c = conn.cursor()
    c.execute('SELECT character, type FROM emojis WHERE id = ?', (emoji_id,))
    emoji = c.fetchone()
    if emoji:
        c.execute('DELETE FROM emojis WHERE id = ?', (emoji_id,))
        conn.commit()
    conn.close()
    return dict(emoji) if emoji else None
