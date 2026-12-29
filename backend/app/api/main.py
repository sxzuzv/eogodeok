from fastapi import APIRouter, Depends

from app.api.deps import verify_token
from app.api.routes import cards, categories, links

# routes/에 만든 라우터는 여기에 등록한다
# 여기에 등록한 모든 API는 토큰을 확인
api_router = APIRouter(dependencies=[Depends(verify_token)])
api_router.include_router(categories.router)
api_router.include_router(cards.router)
api_router.include_router(links.router)
