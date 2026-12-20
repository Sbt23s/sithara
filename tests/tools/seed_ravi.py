"""Fresh customer for the browser suites: ravi@test.com / Test@1234 (verified, no data)."""
import requests
from app.db import execute
r = requests.post("http://127.0.0.1:8769/auth/register", json={"full_name": "Ravi Kumar", "email": "ravi@test.com", "mobile": "9876500001", "password": "Test@1234"})
execute("UPDATE users SET email_verified=1 WHERE email='ravi@test.com'"); print("ravi", r.status_code)
