from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from .validation import validation_handler
from fastapi.middleware.cors import CORSMiddleware
from .config import FRONTEND_ORIGIN
from .routers import admin, auth, chatbot, claims,dashboard, family, insights, mladmin, payments, policies, public, reports

app = FastAPI(title="Claim Analyse API")
app.add_exception_handler(RequestValidationError, validation_handler)

app.add_middleware(CORSMiddleware, allow_origins=[FRONTEND_ORIGIN],
                   allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

app.include_router(auth.router)
app.include_router(family.router)
app.include_router(policies.router)
app.include_router(claims.router)
app.include_router(admin.router)
app.include_router(mladmin.router)
app.include_router(dashboard.router)
app.include_router(payments.router)
app.include_router(reports.router)
app.include_router(insights.router)
app.include_router(public.router)
app.include_router(chatbot.router)


@app.on_event("startup")
def _start_background_jobs():
    from .reminders import start_scheduler
    start_scheduler()


@app.get("/health")
def health():
    return {"status": "ok"}