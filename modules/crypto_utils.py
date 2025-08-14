"""
Minimal crypto utilities for VPS backup system.
Uses Fernet authenticated encryption with PBKDF2 key derivation.
"""

import os
import base64
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.fernet import Fernet


def derive_key_from_password(password, salt):
    """Derive Fernet key from password using PBKDF2-HMAC-SHA256."""
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=100000,
    )
    key = kdf.derive(password.encode())
    return base64.urlsafe_b64encode(key)


def encrypt_file(input_path, output_path, password):
    """Encrypt file with password. Salt stored as first 16 bytes."""
    try:
        salt = os.urandom(16)
        fernet_key = derive_key_from_password(password, salt)
        cipher = Fernet(fernet_key)
        
        with open(input_path, 'rb') as f:
            data = f.read()
        
        encrypted_data = cipher.encrypt(data)
        
        with open(output_path, 'wb') as f:
            f.write(salt)
            f.write(encrypted_data)
        
        return True
    except Exception:
        return False


def decrypt_file(input_path, output_path, password):
    """Decrypt file with password. Reads salt from first 16 bytes."""
    try:
        with open(input_path, 'rb') as f:
            data = f.read()
        
        if len(data) < 16:
            return False
            
        salt = data[:16]
        encrypted_data = data[16:]
        
        fernet_key = derive_key_from_password(password, salt)
        cipher = Fernet(fernet_key)
        
        decrypted_data = cipher.decrypt(encrypted_data)
        
        with open(output_path, 'wb') as f:
            f.write(decrypted_data)
        
        return True
    except Exception:
        return False


def get_encryption_key_from_env():
    """Get password from BACKUP_ENCRYPTION_KEY environment variable."""
    try:
        password = os.environ.get('BACKUP_ENCRYPTION_KEY')
        return password if password else None
    except Exception:
        return None