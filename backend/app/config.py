import dotenv
import os
from dotenv import load_dotenv

load_dotenv()

DB=dict(
    host=os.getenv("DB_HOST","localhost"),
    port=int(os.getenv("DB_PORT","3306")),
    user=os.getenv("DB_USER","root"),
    password=os.getenv("DB_PASSWORD","root123123"),
    database=os.getenv("DB_NAME","insurance_ai"),

)
JWT_SECRET = os.getenv("JWT_SECRET", "HdOpTQpboOUAz_uexiGI29OK97rcMYPvbLd7ozZ-jWCSW6law45_znuJqL3uvEHwoAe7w0CdDsu5lUTTJkNlbA")
JWT_EXPIRE_MINUTES = int(os.getenv("JWT_EXPIRE_MINUTES", "120"))
FRONTEND_ORIGIN = os.getenv("FRONTEND_ORIGIN", "http://localhost:5173")