from fastapi import APIRouter, Depends

from app.api.deps import verify_token

# routes/에 만든 라우터는 여기에 등록한다
# 여기에 등록한 모든 API는 토큰을 확인
api_router = APIRouter(dependencies=[Depends(verify_token)])
