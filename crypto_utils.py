# crypto_utils.py
# Encryption and decryption utilities for IRE server

import base64
try:
    from Crypto.Cipher import AES  # pip install pycryptodome
except Exception:
    raise SystemExit("Install deps first:  pip install flask waitress pycryptodome")

# From BMNet.Security (32 bytes): "sksmsqnwkrkehlsek@@@@@@@@@@@@@@@@"
AES_KEY = ("sksmsqnwkrkehlsek".ljust(32, "@")).encode("utf-8")

# ===== PKCS7 Padding =====
def pkcs7_pad(b: bytes) -> bytes:
    """Add PKCS7 padding to bytes"""
    pad = 16 - (len(b) % 16)
    return b + bytes([pad])*pad

def pkcs7_unpad(b: bytes) -> bytes:
    """Remove PKCS7 padding from bytes"""
    if not b: return b
    pad = b[-1]
    if 1 <= pad <= 16 and b.endswith(bytes([pad])*pad): return b[:-pad]
    return b

# ===== AES Encryption/Decryption =====
def aes_encrypt(b: bytes) -> bytes:
    """Encrypt bytes using AES ECB mode"""
    return AES.new(AES_KEY, AES.MODE_ECB).encrypt(pkcs7_pad(b))

def aes_decrypt(b: bytes) -> bytes:
    """Decrypt bytes using AES ECB mode"""
    return pkcs7_unpad(AES.new(AES_KEY, AES.MODE_ECB).decrypt(b))

# ===== URL-Safe Base64 Conversion =====
def urlsafe_from_b64(b64: str) -> str:
    """Convert standard base64 to URL-safe format"""
    return b64.replace('+','-').replace('/','_').replace('=','$')

def urlsafe_to_b64(us: str) -> str:
    """Convert URL-safe format back to standard base64"""
    return us.replace('-','+').replace('_','/').replace('$','=')

# ===== Combined Encrypt/Decrypt with URL-Safe Base64 =====
def aes_encode_urlsafe(plaintext: bytes) -> str:
    """Encrypt bytes and encode as URL-safe base64 string"""
    return urlsafe_from_b64(base64.b64encode(aes_encrypt(plaintext)).decode("ascii"))

def aes_decode_urlsafe(us: str) -> bytes:
    """Decode URL-safe base64 string and decrypt to bytes"""
    return aes_decrypt(base64.b64decode(urlsafe_to_b64(us)))

# ===== Legacy Function Names (for backward compatibility) =====
_pkcs7_pad = pkcs7_pad
_pkcs7_unpad = pkcs7_unpad
_aes_enc = aes_encrypt
_aes_dec = aes_decrypt
_urlsafe_from_b64 = urlsafe_from_b64
_urlsafe_to_b64 = urlsafe_to_b64
_aes_encode_urlsafe = aes_encode_urlsafe
_aes_decode_urlsafe = aes_decode_urlsafe
