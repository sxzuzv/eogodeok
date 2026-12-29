from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from app.api.main import api_router

app = FastAPI(title="eogodeok")

# 개발 중 프론트 화면의 주소에서 오는 요청만 허용한다
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)


@app.exception_handler(RequestValidationError)
def handle_validation_error(request: Request, error: RequestValidationError):
    # 형식이 틀린 요청의 기본 영어 메시지를 한국어로 바꿈
    return JSONResponse(status_code=422, content={"detail": "입력값이 올바르지 않아요."})
