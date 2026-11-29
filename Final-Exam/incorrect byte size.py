import socket

HOST = "127.0.0.1"
PORT = 5274

s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
s.settimeout(15)

s.connect((HOST, PORT))
s.sendall(b"AUTH|ariel|Final123!")
auth_resp = s.recv(1024).decode(errors="ignore").strip()
print("AUTH:", auth_resp)

otp = input("Enter current 6-digit OTP: ").strip()
s.sendall(f"OTP|{otp}".encode())
otp_resp = s.recv(1024).decode(errors="ignore").strip()
print("OTP:", otp_resp)


s.sendall(b"EVIDENCE|500")
ready = s.recv(1024).decode(errors="ignore").strip()
print("EVIDENCE:", ready)

if ready == "READY":
    s.sendall(b"A" * 50)  # Send only 50 of 500 bytes, then drop connection
    s.close()
    print("Connection intentionally interrupted mid-transfer")

