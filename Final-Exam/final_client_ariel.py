import hashlib
import socket
from getpass import getpass
from pathlib import Path
from PIL import Image
import nmap
import stepic
from cryptography.fernet import Fernet

HOST = "127.0.0.1"
PORT = 5274


def sha256_file(path):
    with open(path, "rb") as file:
        return hashlib.sha256(file.read()).hexdigest()


def decode_manual(path):
    with Image.open(path) as image:
        pixels = list(image.convert("RGBA").getdata())

    decoded_bytes = bytearray()
    for index in range(0, len(pixels) - 1, 2):
        first, second = pixels[index], pixels[index + 1]
        first_bits = "".join(str(channel & 1) for channel in first)
        second_bits = "".join(str(channel & 1) for channel in second)
        value = int(first_bits + second_bits, 2)
        if value == 0:
            break
        decoded_bytes.append(value)

    return decoded_bytes.decode("utf-8", errors="ignore")


client_socket = socket.socket(
    socket.AF_INET,
    socket.SOCK_STREAM
)

try:
    #scan target - ariel konomi
    target_ip = socket.gethostbyname(HOST)
    scanner = nmap.PortScanner()
    scanner.scan(target_ip, "5270-5280", arguments="-sV")

    service_ready = False
    with open("recon_log.txt", "w", encoding="utf-8") as log_file:
        for p in range(5270, 5281):
            if target_ip in scanner.all_hosts() and "tcp" in scanner[target_ip] and p in scanner[target_ip]["tcp"]:
                state = scanner[target_ip]["tcp"][p]["state"]
                name = scanner[target_ip]["tcp"][p]["name"]
                version = scanner[target_ip]["tcp"][p].get("version", "")
            else:
                state = "closed"
                name = "unknown"
                version = ""

            if p == PORT and state == "open":
                service_ready = True

            line = f"Port {p} | {state} | {name} | {version}\n"
            print(line.strip())
            log_file.write(line)

    if not service_ready:
        print("Target service is not available on port", PORT)
        raise ConnectionError("Server is not available")


    ###########################################################
    ##################EVIDENCE CHANGE/ADDITION#################################

    evidence_file = Path("evidence.png")
    before_hash = sha256_file(evidence_file)

    with Image.open(evidence_file) as img:
        raw_msg = stepic.decode(img.convert("RGB"))

    if isinstance(raw_msg, bytes):
        text = raw_msg.decode("utf-8", errors="ignore")
    else:
        text = raw_msg or ""

    if "The Architect" not in text:
        text = decode_manual(evidence_file)

    after_hash = sha256_file(evidence_file)
    assert before_hash == after_hash

    end_pos = text.find("The Architect") + len("The Architect")
    manifesto = text[:end_pos]
    plain_bytes = manifesto.encode("utf-8")
    local_hash = hashlib.sha256(plain_bytes).hexdigest()

    #authentication - ariel konomi
    client_socket.connect((HOST, PORT))

    username = input("Username: ")
    password = getpass("Password: ")

    client_socket.send(("AUTH|" + username + "|" + password).encode())
    response = client_socket.recv(1024).decode()
    print("Server:", response)

    if response == "OTP_REQUIRED":
        otp_code = input("Enter your 6-digit OTP: ")
        client_socket.send(("OTP|" + otp_code).encode())
        final_response = client_socket.recv(1024).decode()
        print("Server:", final_response)

        if final_response == "ACCESS_GRANTED":
            fernet_key = input("Enter Fernet key: ").strip().encode()
            cipher = Fernet(fernet_key)
            encrypted_bytes = cipher.encrypt(plain_bytes)

            with open("architect_manifesto.txt", "w", encoding="utf-8") as out:
                out.write(manifesto)

            print("Saved architect_manifesto.txt")

            client_socket.send(("EVIDENCE|" + str(len(encrypted_bytes))).encode())
            ready = client_socket.recv(1024).decode()
            print("Server:", ready)

            if ready == "READY":
                client_socket.sendall(encrypted_bytes)
                result = client_socket.recv(1024).decode()
                print("Server:", result)
                if result.startswith("ACCEPTED|"):
                    server_hash = result.split("|", 1)[1]
                    print("Local SHA-256: ", local_hash)
                    print("Server SHA-256:", server_hash)
                    print("Hashes match:", local_hash == server_hash)

    while True:
        user_choice = input("Type 'exit' to close the connection and server: ").strip()
        if user_choice.lower() == "exit":
            client_socket.send("EXIT|".encode())
            print("Server:", client_socket.recv(1024).decode())
            break
        print("Invalid input. Type 'exit' to close.")

except (OSError, EOFError) as error:
    print("Error during execution on", HOST, PORT, ":", error)
except KeyboardInterrupt:
    print("Client interrupted via keyboard. Disconnecting...")
finally:
    try:
        client_socket.close()
        print("Disconnected successfully... Goodbye")
    except OSError:
        pass