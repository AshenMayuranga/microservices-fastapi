from fastapi import FastAPI, HTTPException, Request, Depends
from fastapi.responses import JSONResponse
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
import httpx
from typing import Any
from jose import jwt, JWTError
from datetime import datetime, timedelta
import time
import logging

app = FastAPI(title="API Gateway", version="1.0.0")

# ---------------- LOGGING CONFIG ----------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

# ---------------- REQUEST LOGGING MIDDLEWARE ----------------
@app.middleware("http")
async def log_requests(request: Request, call_next):
    start_time = time.time()

    response = await call_next(request)

    process_time = time.time() - start_time

    logging.info(
        f"{request.method} {request.url.path} "
        f"Status: {response.status_code} "
        f"Time: {process_time:.4f}s"
    )

    return response


# ---------------- GLOBAL ERROR HANDLERS ----------------
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": "HTTP Exception",
            "message": exc.detail,
            "path": request.url.path
        }
    )


@app.exception_handler(StarletteHTTPException)
async def starlette_http_exception_handler(request: Request, exc: StarletteHTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": "HTTP Exception",
            "message": exc.detail,
            "path": request.url.path
        }
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content={
            "error": "Validation Error",
            "message": exc.errors(),
            "path": request.url.path
        }
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal Server Error",
            "message": "An unexpected error occurred",
            "path": request.url.path
        }
    )


# ---------------- JWT CONFIG ----------------
SECRET_KEY = "mysecretkey"   # lab purpose only
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

security = HTTPBearer()

# ---------------- SERVICE URLS ----------------
SERVICES = {
    "student": "http://localhost:8001",
    "course": "http://localhost:8002"
}

# ---------------- JWT UTILS ----------------
def create_access_token(data: dict, expires_delta: timedelta | None = None):
    to_encode = data.copy()
    expire = datetime.utcnow() + (expires_delta or timedelta(minutes=15))
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def verify_token(
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    token = credentials.credentials
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid or expired token")


# ---------------- REQUEST FORWARDING ----------------
async def forward_request(service: str, path: str, method: str, **kwargs) -> Any:
    if service not in SERVICES:
        raise HTTPException(status_code=404, detail="Service not found")

    url = f"{SERVICES[service]}{path}"

    async with httpx.AsyncClient() as client:
        try:
            if method == "GET":
                response = await client.get(url, **kwargs)
            elif method == "POST":
                response = await client.post(url, **kwargs)
            elif method == "PUT":
                response = await client.put(url, **kwargs)
            elif method == "DELETE":
                response = await client.delete(url, **kwargs)
            else:
                raise HTTPException(status_code=405, detail="Method not allowed")

            return JSONResponse(
                content=response.json() if response.text else None,
                status_code=response.status_code
            )

        except httpx.RequestError as e:
            raise HTTPException(
                status_code=503,
                detail=f"Service unavailable: {str(e)}"
            )


# ---------------- ROOT ----------------
@app.get("/")
def read_root():
    return {
        "message": "API Gateway is running",
        "available_services": list(SERVICES.keys())
    }


# ---------------- LOGIN ----------------
@app.post("/login")
def login(username: str, password: str):
    if username != "admin" or password != "admin123":
        raise HTTPException(status_code=401, detail="Invalid credentials")

    token = create_access_token(
        data={"sub": username},
        expires_delta=timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    )

    return {
        "access_token": token,
        "token_type": "bearer"
    }


# ---------------- STUDENT ROUTES (PROTECTED) ----------------
@app.get("/gateway/students")
async def get_all_students(token: dict = Depends(verify_token)):
    return await forward_request("student", "/api/students", "GET")


@app.get("/gateway/students/{student_id}")
async def get_student(student_id: int, token: dict = Depends(verify_token)):
    return await forward_request(
        "student",
        f"/api/students/{student_id}",
        "GET"
    )


@app.post("/gateway/students")
async def create_student(
    request: Request,
    token: dict = Depends(verify_token)
):
    body = await request.json()
    return await forward_request(
        "student",
        "/api/students",
        "POST",
        json=body
    )


@app.put("/gateway/students/{student_id}")
async def update_student(
    student_id: int,
    request: Request,
    token: dict = Depends(verify_token)
):
    body = await request.json()
    return await forward_request(
        "student",
        f"/api/students/{student_id}",
        "PUT"
    )


@app.delete("/gateway/students/{student_id}")
async def delete_student(
    student_id: int,
    token: dict = Depends(verify_token)
):
    return await forward_request(
        "student",
        f"/api/students/{student_id}",
        "DELETE"
    )


# ---------------- COURSE ROUTES (PROTECTED) ----------------
@app.get("/gateway/courses")
async def get_all_courses(token: dict = Depends(verify_token)):
    return await forward_request("course", "/api/courses", "GET")


@app.post("/gateway/courses")
async def create_course(
    request: Request,
    token: dict = Depends(verify_token)
):
    body = await request.json()
    return await forward_request(
        "course",
        "/api/courses",
        "POST",
        json=body
    )