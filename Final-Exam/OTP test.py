import socket

HOST = "127.0.0.1"
PORT = 5274

s = socket.socket()
s.settimeout(15)
try:
    s.connect((HOST, PORT))
    s.sendall(b"AUTH|ariel|Final123!")
    auth_resp = s.recv(1024).decode(errors="ignore").strip()
    print("Attempt 1 -> AUTH:", auth_resp)

    otp = input("Enter current 6-digit OTP: ").strip()
    s.sendall(f"OTP|{otp}".encode())
    otp_resp = s.recv(1024).decode(errors="ignore").strip()
    print("Attempt 1 -> OTP:", otp_resp)
finally:
    s.close()

s2 = socket.socket()
s2.settimeout(15)
try:
    s2.connect((HOST, PORT))
    s2.sendall(b"AUTH|ariel|Final123!")
    auth_resp2 = s2.recv(1024).decode(errors="ignore").strip()
    print("Attempt 2 -> AUTH:", auth_resp2)

    s2.sendall(f"OTP|{otp}".encode())
    otp_resp2 = s2.recv(1024).decode(errors="ignore").strip()
    print("Attempt 2 -> OTP:", otp_resp2)
finally:
    s2.close()