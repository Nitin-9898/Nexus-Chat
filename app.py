from flask import Flask, request, jsonify, session, render_template
from flask_socketio import SocketIO, emit
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import database
import os
import time

app = Flask(__name__)
app.secret_key = os.urandom(24)
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')

# Initialize database
database.init_db()

UPLOAD_FOLDER = os.path.join('static', 'emojis')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

active_connections = {}

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/status', methods=['GET'])
def get_status():
    if 'user_id' in session:
        user = database.get_user_by_id(session['user_id'])
        if user:
            return jsonify({
                "logged_in": True,
                "username": user['username'],
                "role": user['role'],
                "is_verified": user['is_verified']
            })
    return jsonify({"logged_in": False})

@app.route('/api/signup', methods=['POST'])
def signup():
    data = request.json
    username = data.get('username')
    password = data.get('password')
    
    if not username or not password:
        return jsonify({"error": "Username and password are required"}), 400
        
    pwd_hash = generate_password_hash(password)
    success = database.create_user(username, pwd_hash)
    
    if success:
        user = database.get_user_by_username(username)
        # If they became main_admin, they are verified automatically
        if user['role'] == 'main_admin':
            return jsonify({"message": "Successfully registered! You are the main admin and automatically verified."})
        else:
            return jsonify({"message": "Successfully registered! Please wait for an admin to verify your account."})
    else:
        return jsonify({"error": "Username already exists"}), 400

@app.route('/api/login', methods=['POST'])
def login():
    data = request.json
    username = data.get('username')
    password = data.get('password')
    
    user = database.get_user_by_username(username)
    if user and check_password_hash(user['password_hash'], password):
        if user['is_banned']:
            return jsonify({"error": "This account has been banned."}), 403
        if user['is_declined']:
            return jsonify({"error": "declined"}), 403
        if not user['is_verified']:
            return jsonify({"error": "Account pending verification from an admin."}), 403
            
        session['user_id'] = user['id']
        session['username'] = user['username']
        session['role'] = user['role']
        return jsonify({
            "message": "Login successful",
            "username": user['username'],
            "role": user['role']
        })
    else:
        return jsonify({"error": "Invalid username or password"}), 401

@app.route('/api/logout', methods=['POST'])
def logout():
    session.clear()
    return jsonify({"message": "Logged out successfully"})

# Admin routes
@app.route('/api/admin/unverified', methods=['GET'])
def get_unverified():
    if 'user_id' not in session or session.get('role') not in ['admin', 'main_admin']:
        return jsonify({"error": "Unauthorized"}), 403
    users = database.get_unverified_users()
    return jsonify(users)

@app.route('/api/admin/verify/<int:user_id>', methods=['POST'])
def verify_user(user_id):
    if 'user_id' not in session or session.get('role') not in ['admin', 'main_admin']:
        return jsonify({"error": "Unauthorized"}), 403
    database.verify_user(user_id)
    return jsonify({"message": "User verified successfully"})

@app.route('/api/admin/decline/<int:user_id>', methods=['POST'])
def decline_user(user_id):
    if 'user_id' not in session or session.get('role') not in ['admin', 'main_admin']:
        return jsonify({"error": "Unauthorized"}), 403
    database.decline_user(user_id)
    return jsonify({"message": "User request declined successfully"})

@app.route('/api/admin/users', methods=['GET'])
def get_all_users():
    if 'user_id' not in session or session.get('role') != 'main_admin':
        return jsonify({"error": "Unauthorized"}), 403
    users = database.get_all_normal_users()
    return jsonify(users)

@app.route('/api/admin/promote/<int:user_id>', methods=['POST'])
def promote_user(user_id):
    if 'user_id' not in session or session.get('role') != 'main_admin':
        return jsonify({"error": "Unauthorized"}), 403
    database.promote_to_admin(user_id)
    return jsonify({"message": "User promoted to admin successfully"})


@app.route('/api/admin/moderate_users', methods=['GET'])
def moderate_users():
    if 'user_id' not in session or session.get('role') not in ['admin', 'main_admin']:
        return jsonify({"error": "Unauthorized"}), 403
    users = database.get_moderation_users()
    return jsonify(users)

@app.route('/api/admin/mute/<int:user_id>/<int:status>', methods=['POST'])
def toggle_mute(user_id, status):
    if 'user_id' not in session or session.get('role') not in ['admin', 'main_admin']:
        return jsonify({"error": "Unauthorized"}), 403
    database.update_mute_status(user_id, status)
    return jsonify({"message": "Mute status updated"})

@app.route('/api/admin/ban/<int:user_id>/<int:status>', methods=['POST'])
def toggle_ban(user_id, status):
    if 'user_id' not in session or session.get('role') not in ['admin', 'main_admin']:
        return jsonify({"error": "Unauthorized"}), 403
    database.update_ban_status(user_id, status)
    if status == 1 and user_id in active_connections:
        for sid in list(active_connections[user_id]):
            socketio.emit('force_disconnect', {"message": "You have been banned."}, to=sid)
    return jsonify({"message": "Ban status updated"})

@app.route('/api/admin/kick/<int:user_id>', methods=['POST'])
def kick_user(user_id):
    if 'user_id' not in session or session.get('role') not in ['admin', 'main_admin']:
        return jsonify({"error": "Unauthorized"}), 403
    database.reset_verification(user_id)
    if user_id in active_connections:
        for sid in list(active_connections[user_id]):
            socketio.emit('force_disconnect', {"message": "You have been kicked by an admin. You will need admin approval to join again."}, to=sid)
    return jsonify({"message": "User kicked and verification reset"})

@app.route('/api/emojis', methods=['GET'])
def get_emojis():
    if 'user_id' not in session:
        return jsonify({"error": "Unauthorized"}), 403
    emojis = database.get_emojis()
    return jsonify(emojis)

@app.route('/api/admin/emojis', methods=['POST'])
def add_emoji():
    if 'user_id' not in session or session.get('role') not in ['admin', 'main_admin']:
        return jsonify({"error": "Unauthorized"}), 403
        
    data = request.json
    character = data.get('character')
    if not character:
        return jsonify({"error": "Emoji character required"}), 400
        
    success = database.add_emoji(character)
    if success:
        return jsonify({"message": "Emoji added successfully"})
    else:
        return jsonify({"error": "Emoji already exists"}), 400

@app.route('/api/admin/emojis/upload', methods=['POST'])
def upload_emoji():
    if 'user_id' not in session or session.get('role') not in ['admin', 'main_admin']:
        return jsonify({"error": "Unauthorized"}), 403
        
    if 'file' not in request.files:
        return jsonify({"error": "No file part"}), 400
        
    file = request.files['file']
    if file.filename == '':
        return jsonify({"error": "No selected file"}), 400
        
    if file:
        filename = secure_filename(file.filename)
        filename = f"{int(time.time())}_{filename}"
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)
        
        rel_path = f"/static/emojis/{filename}"
        success = database.add_emoji(rel_path, type='image')
        if success:
            return jsonify({"message": "Emoji uploaded successfully"})
        else:
            return jsonify({"error": "Database error"}), 500

@app.route('/api/admin/emojis/<int:emoji_id>', methods=['DELETE'])
def delete_emoji(emoji_id):
    if 'user_id' not in session or session.get('role') not in ['admin', 'main_admin']:
        return jsonify({"error": "Unauthorized"}), 403
        
    emoji = database.delete_emoji(emoji_id)
    if emoji and emoji.get('type') == 'image':
        path = emoji.get('character')
        if path.startswith('/static/emojis/'):
            filename = path.replace('/static/emojis/', '')
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            if os.path.exists(filepath):
                os.remove(filepath)
                
    return jsonify({"message": "Emoji deleted successfully"})

# Socket.IO Handlers
@socketio.on('connect')
def connect():
    pass

@socketio.on('disconnect')
def disconnect():
    for uid, sids in active_connections.items():
        if request.sid in sids:
            sids.remove(request.sid)

@socketio.on('join')
def on_join(data):
    if 'user_id' not in session:
        return
        
    uid = session['user_id']
    if uid not in active_connections:
        active_connections[uid] = set()
    active_connections[uid].add(request.sid)
        
    # Send previous messages to the user who just joined
    messages = database.get_messages(100)
    emit('previous_messages', messages)

@socketio.on('send_message')
def on_send_message(data):
    if 'user_id' not in session:
        return
        
    user_id = session['user_id']
    user = database.get_user_by_id(user_id)
    if not user or user['is_banned'] or user['is_muted']:
        return

    msg_text = data.get('message')
    if not msg_text or not msg_text.strip():
        return
        
    saved_message = database.add_message(user_id, msg_text)
    
    # Broadcast to everyone
    emit('receive_message', saved_message, broadcast=True)

if __name__ == '__main__':
    socketio.run(app, host='0.0.0.0', port=5000, debug=True, allow_unsafe_werkzeug=True)
