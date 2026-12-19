from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.roles import router as roles_router
from app.api.auth import router as auth_router
from app.api.attendance import router as attendance_router

from app.api.employees import router as employee_router
from app.core.config import settings
from app.api.face import router as face_router


app = FastAPI(
    title=settings.APP_NAME,
    description="Empireae Company Management CRM API",
    version="1.0.0"
)

# CORS middleware for frontend access
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1):(5173|3002)$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register Employee Management routes
app.include_router(employee_router)
app.include_router(auth_router)
app.include_router(roles_router)
app.include_router(attendance_router)
app.include_router(face_router)



@app.get("/")
def root():
    return {
        "message": "Welcome to Empireae CRM API",
        "status": "Running"
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy"
    }