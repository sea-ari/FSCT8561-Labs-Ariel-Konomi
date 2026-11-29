import socket
import hashlib
import logging
import time
import pyotp
import uuid
from cryptography.fernet import Fernet, InvalidToken

HOST = "127.0.0.1"
PORT = 5274
OTP_INTERVAL = 30
MIN_OTP_SECONDS = 8


def hash_password(password):
    salt = uuid.uuid4().hex
    hashed = hashlib.sha256(salt.encode() + password.encode()).hexdigest()
    return hashed + ":" + salt


def check_password(stored_password, user_input):
    hashed, salt = stored_password.split(":")
    return hashed == hashlib.sha256(salt.encode() + user_input.encode()).hexdigest()


def check_otp_status(secret, otp, last_used_step=None):
    code = otp.strip()
    if len(code) != 6 or not code.isdigit():
        return "incorrect", None

    now = time.time()
    current_step = int(now) // OTP_INTERVAL
    totp = pyotp.TOTP(secret, interval=OTP_INTERVAL)

    if totp.verify(code, for_time=now, valid_window=0):
        if last_used_step is not None and current_step <= last_used_step:
            return "replayed", current_step
        return "valid", current_step

    for offset in (-60, -30, 30, 60):
        if totp.verify(code, for_time=now + offset, valid_window=0):
            return "expired", None

    return "incorrect", None


logging.basicConfig(
    filename="server.log",
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

fernet_key = Fernet.generate_key()
print("Session Fernet key:", fernet_key.decode())
cipher = Fernet(fernet_key)

totp_secret = pyotp.random_base32()
print("Session TOTP secret:", totp_secret)

users = {
    "ariel": {
        "password_hash": hash_password("Final123!"),
        "totp_secret": totp_secret,
        "last_used_step": -1
    }
}

server_socket = socket.socket(
    socket.AF_INET,
    socket.SOCK_STREAM
)

server_socket.bind((HOST, PORT))
server_socket.listen(2)
server_socket.settimeout(1.0)

logging.info("Server started")
server_running = True

#authentication - ariel konomi
try:
    print("Server is waiting for a connection...")
    while server_running:
        try:
            client_socket, client_address = server_socket.accept()
        except socket.timeout:
            continue

        password_verified = False
        mfa_verified = False
        authenticated_user = None
        connected = True
        had_commands = False

        while connected:
            try:
                data = client_socket.recv(1024)

                if not data:
                    if had_commands:
                        print("Client disconnected")
                        logging.warning("Client disconnected unexpectedly")
                    break

                message = data.decode(errors="ignore").strip()
                if "|" not in message:
                    logging.warning("Invalid command format")
                    client_socket.send(
                        "ERROR|Invalid command format".encode()
                    )
                    continue

                parts = message.split("|")
                command = parts[0]

                if command != "EXIT" or had_commands:
                    had_commands = True
                    if not password_verified and not mfa_verified:
                        print("Connected by:", client_address)
                        logging.info("Client connected")

                if command == "AUTH":
                    if len(parts) != 3:
                        logging.warning("Malformed AUTH message")
                        client_socket.send(
                            "ERROR|Malformed AUTH message".encode()
                        )
                        continue

                    username = parts[1]
                    password = parts[2]

                    if username in users and check_password(users[username]["password_hash"], password):
                        password_verified = True
                        mfa_verified = False
                        authenticated_user = username
                        seconds_left = OTP_INTERVAL - (int(time.time()) % OTP_INTERVAL)
                        if seconds_left < MIN_OTP_SECONDS:
                            time.sleep(seconds_left + 1)
                        totp = pyotp.TOTP(users[username]["totp_secret"], interval=OTP_INTERVAL)
                        current_otp = totp.now()
                        seconds_left = OTP_INTERVAL - (int(time.time()) % OTP_INTERVAL)
                        print("Password verified for:", username)
                        print("Test OTP:", current_otp, "Seconds left:", seconds_left)
                        logging.info("Password verified")
                        client_socket.send("OTP_REQUIRED".encode())
                    else:
                        password_verified = False
                        mfa_verified = False
                        authenticated_user = None
                        print("Auth failed for:", username)
                        logging.warning("Authentication failed")
                        client_socket.send("ACCESS_DENIED|Invalid username or password".encode())

                elif command == "OTP":
                    if len(parts) != 2:
                        logging.warning("Malformed OTP message")
                        client_socket.send(
                            "ERROR|Malformed OTP message".encode()
                        )
                        continue

                    otp_code = parts[1]

                    if not password_verified or authenticated_user is None:
                        print("OTP rejected: Password not verified first")
                        logging.warning("OTP rejected before password verification")
                        client_socket.send(
                            "ACCESS_DENIED|Password verification required first".encode()
                        )
                    else:
                        user_record = users[authenticated_user]
                        secret = user_record["totp_secret"]
                        status, used_step = check_otp_status(
                            secret,
                            otp_code,
                            user_record["last_used_step"]
                        )

                        if status == "valid":
                            user_record["last_used_step"] = used_step
                            mfa_verified = True
                            print("Authentication successful for:", authenticated_user)
                            logging.info("MFA authentication succeeded")
                            client_socket.send(
                                "ACCESS_GRANTED".encode()
                            )
                        elif status == "replayed":
                            mfa_verified = False
                            print("OTP replay rejected for:", authenticated_user)
                            logging.warning("OTP replay attempt rejected")
                            client_socket.send(
                                "ACCESS_DENIED|OTP has already been used".encode()
                            )
                        elif status == "expired":
                            mfa_verified = False
                            print("OTP has expired for:", authenticated_user)
                            logging.warning("OTP has expired")
                            client_socket.send(
                                "ACCESS_DENIED|OTP has expired".encode()
                            )
                        else:
                            mfa_verified = False
                            print("OTP is incorrect for:", authenticated_user)
                            logging.warning("OTP is incorrect")
                            client_socket.send(
                                "ACCESS_DENIED|OTP is incorrect".encode()
                            )

                elif command == "EVIDENCE":
                    if not mfa_verified:
                        print("Rejected evidence: MFA not completed")
                        logging.warning("Unauthorized evidence request")
                        client_socket.send("ERROR|MFA required".encode())
                        continue

                    if len(parts) != 2 or not parts[1].isdigit():
                        logging.warning("Invalid EVIDENCE size")
                        client_socket.send("ERROR|Bad size".encode())
                        continue

                    expected_size = int(parts[1])
                    client_socket.send("READY".encode())

                    received_bytes = b""
                    while len(received_bytes) < expected_size:
                        chunk = client_socket.recv(min(4096, expected_size - len(received_bytes)))
                        if not chunk:
                            break
                        received_bytes += chunk

                    if len(received_bytes) != expected_size:
                        print("Incomplete transfer:", len(received_bytes), "of", expected_size)
                        logging.warning("Incomplete evidence transfer")
                        client_socket.send("ERROR|Incomplete transfer".encode())
                        break

                    try:
                        plain_bytes = cipher.decrypt(received_bytes)
                    except InvalidToken:
                        print("Tampered or corrupted payload rejected")
                        logging.warning("Payload integrity check failed")
                        client_socket.send("ERROR|Integrity check failed".encode())
                        continue

                    with open("received_manifesto.txt", "wb") as image:
                        image.write(plain_bytes)

                    saved_hash = hashlib.sha256(plain_bytes).hexdigest()
                    print("Evidence saved under received_manifesto.txt")
                    print("SHA-256:", saved_hash)
                    logging.info("Evidence saved successfully")
                    client_socket.send(("ACCEPTED|" + saved_hash).encode())

                elif command == "EXIT":
                    logging.info("Client requested EXIT")
                    client_socket.send(
                        "OK|Goodbye".encode()
                    )
                    connected = False

                else:
                    logging.warning("Unknown command received")
                    client_socket.send(
                        "ERROR|Unknown command".encode()
                    )

            except (OSError, ConnectionResetError) as error:
                print("Server error:", error)
                logging.error("Socket error occurred")
                break

        client_socket.close()
        if had_commands:
            print("Client disconnected")
            logging.info("Client disconnected")
        if server_running:
            print("Server is waiting for a connection...")

except KeyboardInterrupt:
    print("Keyboard interrupt received while idle. Server disconnecting...")
    logging.info("Server stopped via keyboard interrupt")
finally:
    server_socket.close()
    print("Server disconnected and closed.")
    logging.info("Server closed")