"""Test staff users (test DB only): admin@t.com, rev@t.com"""
from app.db import execute
from app.security import hash_password
for e, n, r in [("admin@t.com", "Asha Admin", "admin"), ("rev@t.com", "Ravi Reviewer", "reviewer")]:
    execute("INSERT INTO users (full_name,email,mobile,password_hash,role) VALUES (%s,%s,'9000000000',%s,%s)", (n, e, hash_password("Strong#Pass123"), r))
print("seeded")
execute("INSERT INTO users (full_name,email,mobile,password_hash,role,is_active) VALUES ('Off User','off@t.com','9000000001',%s,'user',0)", (hash_password("Strong#Pass123"),))
execute("INSERT INTO users (full_name,email,mobile,password_hash,role,email_verified) VALUES ('Neha Sharma','neha@t.com','9876500002',%s,'user',1)", (hash_password("Neha@1234"),))
