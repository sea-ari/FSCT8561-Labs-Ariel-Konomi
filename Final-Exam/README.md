Ariel Konomi - A01375274 FSCT8561 Final

########IMPORTANT NOTE: PLEASE READ THIS BEFORE TRYING TO TEST OUT THE SERVER

Setup requirements:

- final_client_ariel.py
- final_server_ariel.py
- "OTP test.py"
- "incorrect byte size.py"
- evidence.png
- empty.png

Please ensure that python is installed on your testing device and that the following libraries are installed:
Pillow, pyotp, python-nmap, hashlib, logging, stepic, cryptography, getpass

You can do so by entering this command in your command line:

pip install -r requirements.txt

NOTE: Please ensure that nmap and wireshark are also installed for further testing



Steps:

1. Please ensure that all of the above files are within the same folder or directory, as the client and server require access to evidence.png and empty.png to fully work as intended

2. Please run final_server_ariel.py first. This is to ensure that no errors arise when the client tries to connect

3. Then, please run final_client_ariel.py


4. When the client asks for a username and password, please enter the following:

Username: ariel 
Password: Final123!

5. Ensure that you enter the correct OTP within the given timeframe

6. After successful login, please enter the Fernet key given by the server

7. To close the connection, please enter "exit" within the client terminal and hit Ctrl+C on the server terminal


To test for OTP replay, please run final_server_ariel, then run "OTP test.py"

To test for an interrupted transmission, please run final_server_ariel, then run "incorrect byte size.py"


ENJOY!!!
