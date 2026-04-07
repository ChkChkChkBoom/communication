import socket
import threading
import sqlite3
import uuid
import time
import urllib.request
import hashlib
PORT = 5555
DB_FILE = "chat.db"
lock = threading.Lock()
clients = {}
usernames = {}
channels = {}
PASSCODE_SALT = "YIP1dNj0Cx7NsPfx5jfrleMbyr7DkxU7f\
    gLoTKAC5YC8Akhbgv2MLYGXaokb9rRJAPoJMR4KotPi0o\
    aZBXoQBUkCUlCILOFtl6XdJEliRdE8bnz3Zm7fUBIrA5lROh5GbYpIoaIwZDGASgUTCeHjt\
    4ZGkT3vFp8SVHp39HGgHVXiEeXRNVpEycET104LwSMEV6N\
    pllS81xMeARnM32rCtLkRU01mbLfQPCREv4YPSpZjA6F0k16BZerejW9mn1zUXkTKpltuf\
    7LBbOOrcOgIqK4LpvEzg2wOkYB9c1RM8U7jWBBBy3EebLKRS0xUegi1\
"
PASSCODE_HASH = "b516e01361b3f4b093d7d8dbd31c4b6d6b7be52529de3ccd40e5dd643f63f3f1"
def hash_passcode(passcode):
    return hashlib.sha256((PASSCODE_SALT + passcode).encode()).hexdigest()
def init_passcode():
    global PASSCODE_HASH
    if PASSCODE_HASH is not None:
        return
    print("No passcode set.")
    pc = input("Set admin passcode: ").strip()
    PASSCODE_HASH = hash_passcode(pc)
    print("Passcode initialized.")
def verify_passcode(input_pass):
    return hash_passcode(input_pass) == PASSCODE_HASH
def get_local_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except:
        return "127.0.0.1"
    finally:
        s.close()
def get_public_ip():
    try:
        return urllib.request.urlopen("https://api.ipify.org").read().decode()
    except:
        return "Unavailable"
def init_db():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("CREATE TABLE IF NOT EXISTS users (user_id TEXT PRIMARY KEY, nickname TEXT)")
    c.execute("CREATE TABLE IF NOT EXISTS messages (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id TEXT, channel TEXT, content TEXT, timestamp REAL, edited INTEGER DEFAULT 0)")
    c.execute("CREATE TABLE IF NOT EXISTS channels (name TEXT PRIMARY KEY)")
    conn.commit()
    conn.close()
def db_execute(query, args=(), fetch=False):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute(query, args)
    data = c.fetchall() if fetch else None
    conn.commit()
    conn.close()
    return data
def broadcast(message, channel, sender_client=None):
    with lock:
        for client in list(clients.keys()):
            if channels.get(client) == channel and client != sender_client:
                try:
                    client.send((message + "\n").encode("utf-8"))
                except:
                    remove_client(client)
def send_history(client):
    channel = channels.get(client)
    rows = db_execute("SELECT id,user_id,content,timestamp,edited FROM messages WHERE channel=? ORDER BY id",(channel,),fetch=True)
    for msg_id,user_id,content,ts,edited in rows:
        nickname = usernames.get(user_id,user_id)
        edited_tag = " (edited)" if edited else ""
        client.send(f"[{msg_id}] {nickname}: {content}{edited_tag}\n".encode("utf-8"))
def save_all_history():
    rows = db_execute("SELECT id,user_id,channel,content,timestamp,edited FROM messages ORDER BY channel,id",fetch=True)
    filename = "history_all_channels.txt"
    with open(filename,"w",encoding="utf-8") as f:
        current_channel = None
        for msg_id,user_id,channel,content,ts,edited in rows:
            nickname = usernames.get(user_id,user_id)
            edited_tag = " (edited)" if edited else ""
            if channel != current_channel:
                current_channel = channel
                f.write(f"=== Channel: {channel} ===\n")
            f.write(f"[{msg_id}] {nickname}: {content}{edited_tag}\n")
    return filename
def remove_client(client):
    with lock:
        if client in clients:
            user_id = clients[client]
            nickname = usernames.get(user_id,"Unknown")
            channel = channels.get(client)
            del clients[client]
            if client in channels:
                del channels[client]
            broadcast(f"[SERVER] {nickname} left.",channel)
            client.close()
def handle(client):
    user_id = clients[client]
    while True:
        try:
            message = client.recv(1024).decode("utf-8")
            if not message:
                break
            if message == "/help":
                help_text = "[SERVER] Commands: /help /nick /join /msg /save /channels /history"
                client.send((help_text+"\n").encode("utf-8"))
            elif message.startswith("/join "):
                new_channel = message.split(" ",1)[1].strip()
                with lock:
                    channels[client] = new_channel
                db_execute("INSERT OR IGNORE INTO channels (name) VALUES (?)",(new_channel,))
                client.send(f"[SERVER] Joined {new_channel}\n".encode("utf-8"))
                send_history(client)
            elif message.startswith("/nick "):
                new_name = message.split(" ",1)[1].strip()
                with lock:
                    usernames[user_id] = new_name
                db_execute("INSERT OR REPLACE INTO users (user_id,nickname) VALUES (?,?)",(user_id,new_name))
                broadcast(f"[SERVER] {user_id} is now {new_name}",channels.get(client))
            elif message.startswith("/msg "):
                try:
                    _,target_name,msg = message.split(" ",2)
                    target_id=None
                    for uid,name in usernames.items():
                        if name==target_name:
                            target_id=uid
                            break
                    if target_id:
                        for c,uid in clients.items():
                            if uid==target_id:
                                c.send(f"[PM from {usernames[user_id]}] {msg}\n".encode("utf-8"))
                                client.send(f"[PM to {target_name}] {msg}\n".encode("utf-8"))
                    else:
                        client.send("[SERVER] User not found\n".encode("utf-8"))
                except:
                    client.send("[SERVER] Usage: /msg <user> <message>\n".encode("utf-8"))
            elif message.startswith("/save "):
                try:
                    _,passcode = message.split(" ",1)
                    if verify_passcode(passcode.strip()):
                        filename = save_all_history()
                        client.send(f"[SERVER] Saved to {filename}\n".encode("utf-8"))
                    else:
                        client.send("[SERVER] Incorrect passcode\n".encode("utf-8"))
                except:
                    client.send("[SERVER] Usage: /save <passcode>\n".encode("utf-8"))
            else:
                channel = channels.get(client)
                timestamp = time.time()
                db_execute("INSERT INTO messages (user_id,channel,content,timestamp) VALUES (?,?,?,?)",(user_id,channel,message,timestamp))
                broadcast(f"{usernames[user_id]}: {message}",channel,client)
        except:
            break
    remove_client(client)
def receive():
    init_db()
    init_passcode()
    server = socket.socket(socket.AF_INET,socket.SOCK_STREAM)
    server.bind(("0.0.0.0",PORT))
    server.listen()
    local_ip = get_local_ip()
    public_ip = get_public_ip()
    print("Server running")
    print(f"LAN: {local_ip}:{PORT}")
    print(f"Public: {public_ip}:{PORT}")
    while True:
        client,address = server.accept()
        client.send("NICK".encode("utf-8"))
        nickname = client.recv(1024).decode("utf-8")
        user_id = str(uuid.uuid4())
        with lock:
            clients[client]=user_id
            usernames[user_id]=nickname
            channels[client]="general"
        db_execute("INSERT OR IGNORE INTO users (user_id,nickname) VALUES (?,?)",(user_id,nickname))
        db_execute("INSERT OR IGNORE INTO channels (name) VALUES ('general')")
        client.send("[SERVER] Connected to general\n".encode("utf-8"))
        threading.Thread(target=handle,args=(client,),daemon=True).start()
receive()
