const socket = io({ autoConnect: false });
let currentUser = null;

// UI Elements
const toastEl = document.getElementById('toast');
const authSection = document.getElementById('auth-section');
const chatSection = document.getElementById('chat-section');
const adminSection = document.getElementById('admin-section');
const loginForm = document.getElementById('login-form');
const signupForm = document.getElementById('signup-form');
const tbLogin = document.getElementById('tab-login');
const tbSignup = document.getElementById('tab-signup');
const adminPanelBtn = document.getElementById('admin-panel-btn');
const messagesContainer = document.getElementById('messages-container');
const messageForm = document.getElementById('message-form');
const messageInput = document.getElementById('message-input');
const emojiPicker = document.getElementById('emoji-picker');
let emojis = [];

// Initialize
window.onload = async () => {
    checkStatus();
};

function showToast(message, type = 'success') {
    toastEl.textContent = message;
    toastEl.className = `toast show ${type}`;
    setTimeout(() => {
        toastEl.className = 'toast';
    }, 3000);
}

function switchAuthTab(tab) {
    if (tab === 'login') {
        loginForm.classList.remove('hidden');
        signupForm.classList.add('hidden');
        tbLogin.classList.add('active');
        tbSignup.classList.remove('active');
    } else {
        loginForm.classList.add('hidden');
        signupForm.classList.remove('hidden');
        tbLogin.classList.remove('active');
        tbSignup.classList.add('active');
    }
}

function showView(viewId) {
    [authSection, chatSection, adminSection].forEach(el => el.classList.remove('active'));
    document.getElementById(viewId).classList.add('active');
}

async function checkStatus() {
    try {
        const res = await fetch('/api/status');
        const data = await res.json();
        
        if (data.logged_in && data.is_verified) {
            currentUser = data;
            enterChat();
        } else {
            showView('auth-section');
            if (data.logged_in && !data.is_verified) {
                showToast("Account pending admin verification.", "error");
            }
        }
    } catch(err) {
        console.error(err);
    }
}

async function handleLogin(e) {
    e.preventDefault();
    const username = document.getElementById('login-username').value;
    const password = document.getElementById('login-password').value;
    
    try {
        const res = await fetch('/api/login', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({username, password})
        });
        const data = await res.json();
        
        if (res.ok) {
            showToast("Logged in successfully!");
            checkStatus();
            document.getElementById('login-password').value = '';
        } else {
            if (data.error === 'declined') {
                document.getElementById('decline-modal').classList.remove('hidden');
            } else {
                showToast(data.error, "error");
            }
        }
    } catch(err) {
        showToast("Error connecting to server", "error");
    }
}

async function handleSignup(e) {
    e.preventDefault();
    const username = document.getElementById('signup-username').value;
    const password = document.getElementById('signup-password').value;
    
    try {
        const res = await fetch('/api/signup', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({username, password})
        });
        const data = await res.json();
        
        if (res.ok) {
            showToast(data.message);
            switchAuthTab('login');
            document.getElementById('signup-form').reset();
        } else {
            showToast(data.error, "error");
        }
    } catch(err) {
        showToast("Error connecting to server", "error");
    }
}

async function handleLogout() {
    await fetch('/api/logout', { method: 'POST' });
    socket.disconnect();
    currentUser = null;
    showView('auth-section');
    messagesContainer.innerHTML = '';
}

function enterChat() {
    showView('chat-section');
    document.getElementById('current-user-info').innerHTML = `Logged in as <b>${currentUser.username}</b> <span>(${currentUser.role})</span>`;
    
    if (currentUser.role === 'main_admin' || currentUser.role === 'admin') {
        adminPanelBtn.classList.remove('hidden');
    } else {
        adminPanelBtn.classList.add('hidden');
    }
    
    fetchEmojis();
    
    socket.connect();
    socket.emit('join', { username: currentUser.username });
}

// Emoji Logic
async function fetchEmojis() {
    try {
        const res = await fetch('/api/emojis');
        emojis = await res.json();
        renderEmojiPicker();
    } catch(err) {
        console.error("Failed to load emojis", err);
    }
}

function renderEmojiPicker() {
    if(!emojiPicker) return;
    emojiPicker.innerHTML = '';
    if(emojis.length === 0) {
        emojiPicker.innerHTML = '<div style="grid-column: 1/-1; text-align: center; color: var(--text-secondary); font-size: 0.8rem;">No emojis</div>';
        return;
    }
    emojis.forEach(e => {
        const span = document.createElement('span');
        span.className = 'emoji-item';
        if (e.type === 'image') {
            span.innerHTML = `<img src="${e.character}" class="chat-emoji">`;
        } else {
            span.textContent = e.character;
        }
        span.onclick = () => {
            if (e.type === 'image') {
                messageInput.value += `:emoji_${e.id}: `;
            } else {
                messageInput.value += e.character;
            }
            messageInput.focus();
            emojiPicker.classList.add('hidden');
        };
        emojiPicker.appendChild(span);
    });
}

function toggleEmojiPicker(e) {
    if (e) e.preventDefault();
    emojiPicker.classList.toggle('hidden');
}

document.addEventListener('click', (e) => {
    if (!e.target.closest('.input-wrapper')) {
        emojiPicker?.classList.add('hidden');
    }
});

// Socket.IO Events
socket.on('previous_messages', (messages) => {
    messagesContainer.innerHTML = '';
    messages.forEach(msg => appendMessage(msg));
    scrollToBottom();
});

socket.on('receive_message', (msg) => {
    appendMessage(msg);
    scrollToBottom();
});

socket.on('force_disconnect', (data) => {
    showToast(data.message, "error");
    handleLogout();
});

function sendMessage(e) {
    e.preventDefault();
    const msg = messageInput.value.trim();
    if (msg) {
        socket.emit('send_message', { message: msg });
        messageInput.value = '';
    }
}

function appendMessage(msg) {
    const isSelf = msg.username === currentUser.username;
    const msgEl = document.createElement('div');
    msgEl.className = `message ${isSelf ? 'self' : 'other'}`;
    
    let roleBadge = '';
    if (msg.role === 'main_admin') roleBadge = `<span class="role-tag role-main_admin">Main Admin</span>`;
    else if (msg.role === 'admin') roleBadge = `<span class="role-tag role-admin">Admin</span>`;

    const time = new Date(msg.timestamp).toLocaleTimeString([], {hour: '2-digit', minute:'2-digit'});
    
    // Parse custom image emojis
    let messageText = msg.message;
    messageText = messageText.replace(/:emoji_(\d+):/g, (match, idStr) => {
        const id = parseInt(idStr);
        const emoji = emojis.find(e => e.id === id && e.type === 'image');
        if (emoji) {
            return `<img src="${emoji.character}" class="chat-emoji" alt="emoji">`;
        }
        return match;
    });
    
    msgEl.innerHTML = `
        <div class="msg-header">
            <span><b>${msg.username}</b> ${roleBadge}</span>
            <span>${time}</span>
        </div>
        <div class="msg-body">${messageText}</div>
    `;
    messagesContainer.appendChild(msgEl);
}

function scrollToBottom() {
    messagesContainer.scrollTop = messagesContainer.scrollHeight;
}

// Admin Panel
async function openAdminPanel() {
    showView('admin-section');
    loadUnverifiedUsers();
    loadModerationList();
    loadAdminEmojis();
    
    if (currentUser.role === 'main_admin') {
        document.getElementById('main-admin-block').classList.remove('hidden');
        loadAllNormalUsers();
    }
}

function closeAdminPanel() {
    showView('chat-section');
}

async function loadUnverifiedUsers() {
    const res = await fetch('/api/admin/unverified');
    const users = await res.json();
    const list = document.getElementById('unverified-list');
    list.innerHTML = '';
    
    if (users.length === 0) {
        list.innerHTML = '<p class="helper-text">No pending verifications.</p>';
        return;
    }
    
    users.forEach(u => {
        const li = document.createElement('li');
        li.innerHTML = `
            <span>${u.username}</span>
            <div style="display: flex; gap: 0.5rem;">
                <button class="btn action-btn verify-btn" onclick="verifyUser(${u.id})">Approve</button>
                <button class="btn action-btn decline-btn" onclick="declineUser(${u.id})">Decline</button>
            </div>
        `;
        list.appendChild(li);
    });
}

async function verifyUser(userId) {
    const res = await fetch(`/api/admin/verify/${userId}`, { method: 'POST' });
    if (res.ok) {
        showToast("User verified!");
        loadUnverifiedUsers();
    }
}

async function declineUser(userId) {
    const res = await fetch(`/api/admin/decline/${userId}`, { method: 'POST' });
    if (res.ok) {
        showToast("User request declined!");
        loadUnverifiedUsers();
    }
}

function closeDeclineModal() {
    document.getElementById('decline-modal').classList.add('hidden');
}

async function loadAllNormalUsers() {
    const res = await fetch('/api/admin/users');
    const users = await res.json();
    const list = document.getElementById('verified-users-list');
    list.innerHTML = '';
    
    if (users.length === 0) {
        list.innerHTML = '<p class="helper-text">No normal users available to promote.</p>';
        return;
    }
    
    users.forEach(u => {
        const li = document.createElement('li');
        li.innerHTML = `
            <span>${u.username}</span>
            <button class="btn action-btn promote-btn" onclick="promoteUser(${u.id})">Make Admin</button>
        `;
        list.appendChild(li);
    });
}

async function promoteUser(userId) {
    const res = await fetch(`/api/admin/promote/${userId}`, { method: 'POST' });
    if (res.ok) {
        showToast("User promoted to Admin!");
        loadAllNormalUsers();
    }
}

async function loadModerationList() {
    const res = await fetch('/api/admin/moderate_users');
    const users = await res.json();
    const list = document.getElementById('moderation-list');
    list.innerHTML = '';
    
    if (users.length === 0) {
        list.innerHTML = '<p class="helper-text">No active users to moderate.</p>';
        return;
    }
    
    users.forEach(u => {
        const li = document.createElement('li');
        li.style.flexWrap = 'wrap';
        li.innerHTML = `
            <span style="flex: 1; min-width: 100px;">${u.username}</span>
            <div style="display: flex; gap: 0.5rem; flex-wrap: wrap;">
                <button class="btn action-btn logout-btn" onclick="kickUser(${u.id})">Kick</button>
                <button class="btn action-btn ${u.is_muted ? 'admin-btn' : 'secondary-btn'}" onclick="toggleMute(${u.id}, ${u.is_muted ? 0 : 1})">${u.is_muted ? 'Unmute' : 'Mute'}</button>
                <button class="btn action-btn ${u.is_banned ? 'admin-btn' : 'secondary-btn'}" style="border-color: var(--danger-color); color: ${u.is_banned ? 'white' : 'var(--danger-color)'}; background: ${u.is_banned ? 'var(--danger-color)' : 'transparent'};" onclick="toggleBan(${u.id}, ${u.is_banned ? 0 : 1})">${u.is_banned ? 'Unban' : 'Ban'}</button>
            </div>
        `;
        list.appendChild(li);
    });
}

async function kickUser(userId) {
    const res = await fetch(`/api/admin/kick/${userId}`, { method: 'POST' });
    if (res.ok) {
        showToast("User kicked!");
    }
}

async function toggleMute(userId, status) {
    const res = await fetch(`/api/admin/mute/${userId}/${status}`, { method: 'POST' });
    if (res.ok) {
        showToast(status ? "User muted!" : "User unmuted!");
        loadModerationList();
    }
}

async function toggleBan(userId, status) {
    const res = await fetch(`/api/admin/ban/${userId}/${status}`, { method: 'POST' });
    if (res.ok) {
        showToast(status ? "User banned!" : "User unbanned!");
        loadModerationList();
    }
}

// Admin Emoji Management
async function loadAdminEmojis() {
    const list = document.getElementById('emojis-list');
    list.innerHTML = '';
    
    const res = await fetch('/api/emojis');
    const data = await res.json();
    
    if (data.length === 0) {
        list.innerHTML = '<p class="helper-text">No emojis added yet.</p>';
        return;
    }
    
    data.forEach(e => {
        const li = document.createElement('li');
        let content = e.type === 'image' ? `<img src="${e.character}" class="chat-emoji">` : `<span style="font-size: 1.5rem;">${e.character}</span>`;
        li.innerHTML = `
            <div>${content}</div>
            <button class="btn action-btn logout-btn" onclick="deleteEmoji(${e.id})">Delete</button>
        `;
        list.appendChild(li);
    });
}

async function addEmoji() {
    const input = document.getElementById('new-emoji-input');
    const character = input.value.trim();
    if (!character) return;
    
    try {
        const res = await fetch('/api/admin/emojis', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({ character })
        });
        const data = await res.json();
        
        if (res.ok) {
            showToast("Emoji added!");
            input.value = '';
            loadAdminEmojis();
            fetchEmojis();
        } else {
            showToast(data.error || "Failed to add emoji", "error");
        }
    } catch(err) {
        showToast("Error connecting to server", "error");
    }
}

async function deleteEmoji(id) {
    try {
        const res = await fetch(`/api/admin/emojis/${id}`, { method: 'DELETE' });
        if (res.ok) {
            showToast("Emoji deleted!");
            loadAdminEmojis();
            fetchEmojis();
        }
    } catch(err) {
        showToast("Error connecting to server", "error");
    }
}

async function uploadEmoji() {
    const fileInput = document.getElementById('emoji-file-input');
    if (!fileInput.files || fileInput.files.length === 0) return;
    
    const formData = new FormData();
    formData.append('file', fileInput.files[0]);
    
    try {
        const res = await fetch('/api/admin/emojis/upload', {
            method: 'POST',
            body: formData
        });
        const data = await res.json();
        
        if (res.ok) {
            showToast("Image emoji uploaded!");
            fileInput.value = '';
            loadAdminEmojis();
            fetchEmojis();
        } else {
            showToast(data.error || "Failed to upload image", "error");
        }
    } catch(err) {
        showToast("Error connecting to server", "error");
    }
}
