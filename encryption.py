import json
from cryptography.fernet import Fernet
from config import Config

fernet = Fernet(Config.FERNET_KEY)

def encrypt_obj(obj):
    return fernet.encrypt(json.dumps(obj).encode()).decode()

def decrypt_obj(token):
    return json.loads(fernet.decrypt(token.encode()).decode())
