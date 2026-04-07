import socket
import threading

PORT = 5555
# Set AUTO to True to use the listed LAN or public IP without prompting
AUTO = False
AUTO_HOST = "10.65.72.39"  # Change to LAN or public IP if desired

def parse_host_input(inp):
    inp = inp.strip()
    if ":" in inp:
        host, port = inp.split(":", 1)
        return host, int(port)
    return inp, PORT

def choose_connection():
    if AUTO:
        print(f"[AUTO] Connecting to {AUTO_HOST}:{PORT}")
        return AUTO_HOST, PORT

    print("Connection type:")
    print("1) LAN")
    print("2) Manual (IP or IP:PORT)")

    choice = input("> ").strip()

    if choice == "1":
        host = input("LAN IP: ")
        return parse_host_input(host)
    else:
        host = input("Enter address: ")
        return parse_host_input(host)

HOST, PORT = choose_connection()

nickname = input("Nickname: ")

client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

try:
    client.connect((HOST, PORT))
except Exception as e:
    print(f"Connection failed: {e}")
    exit()

def receive():
    while True:
        try:
            message = client.recv(1024).decode("utf-8")

            if message == "NICK":
                client.send(nickname.encode("utf-8"))
            else:
                print(message)

        except:
            print("Disconnected.")
            client.close()
            break

def write():
    global nickname
    while True:
        msg = input()

        if msg == "/quit":
            client.close()
            break

        elif msg.startswith("/nick "):
            nickname = msg.split(" ", 1)[1].strip()
            client.send(msg.encode("utf-8"))

        else:
            client.send(msg.encode("utf-8"))

threading.Thread(target=receive, daemon=True).start()
threading.Thread(target=write, daemon=True).start()

while True:
    pass
