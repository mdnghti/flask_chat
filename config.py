import os
import secrets

class Config:
    SECRET_KEY = secrets.token_hex(32)
    BASE_DIR = os.path.abspath(os.path.dirname(__file__))
    SQLALCHEMY_DATABASE_URI = 'sqlite:///' + os.path.join(BASE_DIR, 'chat.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
