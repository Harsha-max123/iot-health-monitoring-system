"""Create the first administrator: python create_admin.py "Admin" admin@mail.com password"""
import sys
from werkzeug.security import generate_password_hash
from db import query
name, email, pw = sys.argv[1:4]
query("INSERT INTO administrator (name,email,password) VALUES (%s,%s,%s)",
      (name, email, generate_password_hash(pw)), commit=True)
print("Admin created")
