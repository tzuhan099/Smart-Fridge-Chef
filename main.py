"""
Smart Fridge Chef - FastAPI 後端 (進階版)
增強功能：快取、詳細日誌、錯誤恢復、速率限制
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, validator
from typing import List, Optional, Dict
import json
import os
import httpx
import logging
from datetime import datetime, timedelta
import hashlib
from functools import lru_cache
from dotenv import load_dotenv

load_dotenv()
# ==================== 日誌配置 ====================
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# ==================== 環境變數設置 ====================
GEMINI_API_KEY = os.getenv('GEMINI_API_KEY')
CLOUDFLARE_API_TOKEN = os.getenv('CLOUDFLARE_API_TOKEN')
CLOUDFLARE_ACCOUNT_ID = os.getenv('CLOUDFLARE_ACCOUNT_ID')
ENV = os.getenv('ENV', 'development')
if not GEMINI_API_KEY:
    raise ValueError("缺少 GEMINI_API_KEY")

if not CLOUDFLARE_API_TOKEN:
    raise ValueError("缺少 CLOUDFLARE_API_TOKEN")

if not CLOUDFLARE_ACCOUNT_ID:
    raise ValueError("缺少 CLOUDFLARE_ACCOUNT_ID")
# ==================== 快取存儲 ====================
class RecipeCache:
    """簡單的食譜快取機制"""
    def __init__(self, max_size: int = 100):
        self.cache: Dict = {}
        self.max_size = max_size
        self.access_times: Dict = {}
    
    def get_key(
        self,
        ingredients: List[str],
        style: str,
        difficulty: str,
        dietary_restrictions: List[str],
        kitchen_equipment: List[str],
    ) -> str:
        """根據輸入生成快取鍵"""
        content = (
            f"{','.join(sorted(ingredients))}_"
            f"{style}_"
            f"{difficulty}_"
            f"{','.join(sorted(dietary_restrictions))}_"
            f"{','.join(sorted(kitchen_equipment))}"
        )

        return hashlib.md5(content.encode()).hexdigest()
    
    def get(self, key: str) -> Optional[dict]:
        """獲取快取的食譜"""
        if key in self.cache:
            self.access_times[key] = datetime.now()
            logger.info(f"✅ 快取命中: {key[:8]}...")
            return self.cache[key]
        return None
    
    def set(self, key: str, value: dict):
        """存儲食譜到快取"""
        if len(self.cache) >= self.max_size:
            # 移除最舊的項目
            oldest_key = min(self.access_times, key=self.access_times.get)
            del self.cache[oldest_key]
            del self.access_times[oldest_key]
            logger.info(f"⚠️ 快取已滿，移除最舊項目")
        
        self.cache[key] = value
        self.access_times[key] = datetime.now()
        logger.info(f"💾 快取已存儲: {key[:8]}...")

recipe_cache = RecipeCache()

# ==================== FastAPI 應用 ====================
app = FastAPI(
    title="Smart Fridge Chef API (Advanced)",
    description="AI 剩食創意主廚 - 增強版本，包含快取、日誌和錯誤恢復",
    version="2.0.0"
)

# ==================== CORS 設置 ====================
allowed_origins = [
    "http://localhost:8001",
    "http://localhost:3000",
    "http://127.0.0.1:8001",
]

if ENV == "production":
    allowed_origins = [
        "https://yourdomain.com",
        "https://www.yourdomain.com"
    ]
else:
    allowed_origins = ["*"]  # 開發環境允許所有

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ==================== 資料模型 ====================
class RecipeRequest(BaseModel):
    """食譜生成請求模型"""
    ingredients: List[str]
    dietary_restrictions: Optional[List[str]] = []
    kitchen_equipment: Optional[List[str]] = []
    cooking_time: int = 30
    difficulty: str = "medium"
    style: str = "creative"
    constraint_prompt: str
    use_cache: bool = True  # 是否使用快取
    
    @validator('ingredients')
    def validate_ingredients(cls, v):
        if not v or len(v) == 0:
            raise ValueError('至少需要一種食材')
        if len(v) > 20:
            raise ValueError('最多可輸入 20 種食材')
        return [ing.strip() for ing in v]
    
    @validator('cooking_time')
    def validate_cooking_time(cls, v):
        if v < 5 or v > 480:
            raise ValueError('烹飪時間須在 5 至 480 分鐘之間')
        return v


class RecipeResponse(BaseModel):
    """食譜生成響應模型"""
    recipe: dict
    image_url: Optional[str] = None
    cached: bool = False
    generation_time: float = 0


class ModifyRecipeRequest(BaseModel):
    """食譜修改請求模型"""
    current_recipe: dict
    modification_request: str
    ingredients: Optional[List[str]] = []
    dietary_notes: Optional[str] = ""


# ==================== API 調用封裝 ====================
class GeminiClient:
    """Gemini API 客戶端"""
    
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.model = "gemini-2.5-flash"
        
        self.base_url = "https://generativelanguage.googleapis.com/v1beta/models"
        self.timeout = 30.0
    
    async def generate(self, prompt: str) -> str:
        """調用 Gemini API 生成內容"""
        headers = {"Content-Type": "application/json"}
        
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.3,
                "topP": 0.9,
                "topK": 40,
                "maxOutputTokens": 8192,
            }
        }
        
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                logger.info("📤 向 Gemini API 發送請求...")
                url = f"{self.base_url}/{self.model}:generateContent?key={self.api_key}"
                response = await client.post(
                    url,
                    json=payload,
                    headers=headers
                )
                
                if response.status_code != 200:
                    error_msg = f"Gemini API 錯誤 ({response.status_code}): {response.text[:200]}"
                    logger.error(error_msg)
                    raise HTTPException(status_code=500, detail=error_msg)
                
                result = response.json()
                
                if "candidates" not in result or not result["candidates"]:
                    logger.error("❌ Gemini API 未返回有效內容")
                    raise HTTPException(status_code=500, detail="Gemini API 未返回有效內容")

                text = result["candidates"][0]["content"]["parts"][0]["text"]
                logger.info("✅ Gemini API 返回成功")
                return text
                
        except httpx.TimeoutException:
            logger.error("⏱️ Gemini API 請求超時")
            raise HTTPException(status_code=504, detail="Gemini API 請求超時")
        except httpx.RequestError as e:
            logger.error(f"❌ HTTP 請求失敗: {str(e)}")
            raise HTTPException(status_code=503, detail="無法連接到 Gemini API")


class CloudflareClient:
    """Cloudflare Workers AI 客戶端"""
    
    def __init__(self, api_token: str, account_id: str):
        self.api_token = api_token
        self.account_id = account_id
        self.base_url = (
            f"https://api.cloudflare.com/client/v4/accounts/"
            f"{account_id}/ai/run/"
            "@cf/bytedance/stable-diffusion-xl-lightning"
        )
        self.timeout = 60.0
    
    async def generate_image(self, prompt: str) -> Optional[str]:
        """調用 Cloudflare Workers AI 生成圖像"""
        headers = {
            "Authorization": f"Bearer {self.api_token}",
            "Content-Type": "application/json",
        }
        
        payload = {
            "prompt": prompt,
        }
        
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                logger.info("🎨 向 Cloudflare 發送圖像生成請求...")
                response = await client.post(
                    self.base_url,
                    json=payload,
                    headers=headers
                )
                
                if response.status_code != 200:
                    logger.warning(
                        f"⚠️ Cloudflare API 返回 "
                        f"{response.status_code}: "
                        f"{response.text}"
                    )
                    return None
                
                content_type = response.headers.get(
                    "content-type",
                    ""
                )

                # binary image
                if "image" in content_type:

                    import base64

                    image_base64 = base64.b64encode(
                        response.content
                    ).decode()

                    return (
                        f"data:image/png;base64,"
                        f"{image_base64}"
                    )

                # json response
                try:

                    result = response.json()

                    if (
                        "result" in result
                        and "image" in result["result"]
                    ):

                        return (
                            "data:image/png;base64,"
                            f"{result['result']['image']}"
                        )

                except Exception:
                    pass

                return None

        except Exception as e:

            logger.warning(
                f"⚠️ 圖片生成失敗: {str(e)}"
            )

            return None


# ==================== 初始化客戶端 ====================
gemini_client = GeminiClient(GEMINI_API_KEY)
cloudflare_client = CloudflareClient(CLOUDFLARE_API_TOKEN, CLOUDFLARE_ACCOUNT_ID)

# ==================== 食譜處理函數 ====================
async def generate_recipe_internal(constraint_prompt: str) -> dict:
    """生成食譜（強化 JSON 修復版）"""

    import re
    import json

    try:
        text_response = await gemini_client.generate(
            constraint_prompt
        )

        logger.info(
            f"📄 Gemini raw output: {text_response[:500]}"
        )

        # ========= 清理 markdown =========
        cleaned = re.sub(
            r"```json|```",
            "",
            text_response,
            flags=re.IGNORECASE
        ).strip()

        # ========= 抓 JSON =========
        start = cleaned.find("{")
        end = cleaned.rfind("}")

        if start == -1 or end == -1:
            raise HTTPException(
                status_code=500,
                detail="AI 沒有回傳合法 JSON"
            )

        json_str = cleaned[start:end + 1]

        # ========= 修復 trailing commas =========
        json_str = re.sub(
            r",(\s*[}\]])",
            r"\1",
            json_str
        )

        # ========= JSON parse =========
        try:
            recipe_data = json.loads(json_str)

        except json.JSONDecodeError as e:

            logger.error(
                f"❌ JSON parse error: {str(e)}"
            )

            logger.error(
                f"❌ Broken JSON: {json_str[:1000]}"
            )

            raise HTTPException(
                status_code=500,
                detail="AI 回傳格式錯誤"
            )

        # ========= 基本驗證 =========
        required_fields = [
            "dishName",
            "ingredients",
            "steps",
            "tips",
            "nutritionHighlight",
        ]

        for field in required_fields:
            if field not in recipe_data:
                raise HTTPException(
                    status_code=500,
                    detail=f"缺少欄位: {field}"
                )

        return recipe_data

    except HTTPException:
        raise

    except Exception as e:

        logger.error(
            f"❌ generate_recipe_internal error: {str(e)}",
            exc_info=True
        )

        raise HTTPException(
            status_code=500,
            detail=str(e)
        )

async def generate_image_internal(
    dish_name: str,
    ingredients: Optional[List[str]] = None,
) -> Optional[str]:

    ingredients_str = ""
    if ingredients:
        ingredients_str = f"made with {', '.join(ingredients[:6])}, "

    prompt = (
        f"Photorealistic food photography of {dish_name}, "
        f"{ingredients_str}"
        f"shot on professional DSLR camera, "
        f"natural soft lighting, shallow depth of field, "
        f"restaurant quality plating on white ceramic plate, "
        f"wooden table background, "
        f"ultra high detail, 8k resolution, "
        f"no illustration, no cartoon, no anime, no drawing, "
        f"real cooked dish"
    )

    try:
        return await cloudflare_client.generate_image(prompt)

    except Exception as e:

        logger.warning(
            f"⚠️ 圖片生成失敗: {str(e)}"
        )

        return None


# ==================== API 路由 ====================

@app.get("/health")
async def health_check():
    """健康檢查端點"""
    logger.info("🏥 健康檢查請求")
    return {
        "status": "healthy",
        "service": "Smart Fridge Chef API",
        "version": "2.0.0",
        "environment": ENV,
        "timestamp": datetime.now().isoformat(),
        "cache_size": len(recipe_cache.cache)
    }


@app.post("/api/generate-recipe", response_model=RecipeResponse)
async def generate_recipe(request: RecipeRequest):
    """
    生成創意食譜
    
    特性：
    - 快取機制（可選）
    - 詳細日誌記錄
    - 錯誤恢復
    - 並行生成（食譜+圖像）
    """
    
    import time
    start_time = time.time()
    
    logger.info(f"🍳 新的食譜請求: 食材={request.ingredients}")
    
    try:
        # 檢查快取
        if request.use_cache:
            cache_key = recipe_cache.get_key(
                request.ingredients,
                request.style,
                request.difficulty,
                request.dietary_restrictions,
                request.kitchen_equipment,
            )
            cached_recipe = recipe_cache.get(cache_key)
            if cached_recipe:
                elapsed = time.time() - start_time
                return RecipeResponse(
                    recipe=cached_recipe,
                    cached=True,
                    generation_time=elapsed
                )
        else:
            cache_key = None
            logger.info("⏭️ 跳過快取")
        
        # 生成食譜和圖像
        logger.info("🤖 開始生成食譜和圖像...")
        
        # 並行執行
        recipe_data = await generate_recipe_internal(request.constraint_prompt)
        image_url = None
        
        if not recipe_data:
            raise HTTPException(status_code=500, detail="AI 沒有回傳食譜")

        if isinstance(recipe_data, dict) and recipe_data.get("dishName"):
            image_url = await generate_image_internal(recipe_data["dishName"], request.ingredients)
        
        # 存儲到快取
        if request.use_cache and cache_key:
            recipe_cache.set(cache_key, recipe_data)
        
        elapsed = time.time() - start_time
        logger.info(f"✅ 食譜生成完成，耗時 {elapsed:.2f} 秒")
        
        return RecipeResponse(
            recipe=recipe_data,
            image_url=image_url,
            cached=False,
            generation_time=elapsed
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ 生成食譜時出錯: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"生成食譜時出錯: {str(e)}"
        )


@app.post("/api/modify-recipe", response_model=RecipeResponse)
async def modify_recipe(request: ModifyRecipeRequest):
    """根據使用者對話修改已生成的食譜"""
    import time
    start_time = time.time()

    logger.info(f"✏️ 食譜修改請求: {request.modification_request}")

    dietary_note = f"\n[使用者備料備註]\n{request.dietary_notes}" if request.dietary_notes else ""

    modify_prompt = f"""你是一位創意主廚，正在協助修改一道已生成的食譜。

[目前食譜]
{json.dumps(request.current_recipe, ensure_ascii=False, indent=2)}

[使用者修改要求]
{request.modification_request}
{dietary_note}

[修改規則]
1. 根據使用者的要求進行調整，其他部分盡量保持原樣
2. 確保修改後所有食材組合不存在食物相剋問題
3. 嚴格遵守使用者的備料備註（過敏原、不想加的食材）
4. 若使用者要求移除某食材，確保從 ingredients 和 steps 中都刪除

[輸出格式]
請只輸出合法 JSON，不要 markdown，不要任何文字說明：
{{
    "dishName": "料理名稱",
    "explanation": "說明（50字內）",
    "ingredients": [{{"name": "食材名", "amount": "用量", "notes": "備註"}}],
    "steps": ["步驟1", "步驟2"],
    "tips": "料理建議（100字內）",
    "nutritionHighlight": "營養亮點"
}}"""

    try:
        recipe_data = await generate_recipe_internal(modify_prompt)
        image_url = None
        if recipe_data.get("dishName"):
            image_url = await generate_image_internal(recipe_data["dishName"], request.ingredients)

        elapsed = time.time() - start_time
        logger.info(f"✅ 食譜修改完成，耗時 {elapsed:.2f} 秒")

        return RecipeResponse(
            recipe=recipe_data,
            image_url=image_url,
            cached=False,
            generation_time=elapsed,
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ 修改食譜時出錯: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"修改食譜時出錯: {str(e)}")


@app.get("/cache/stats")
async def cache_stats():
    """獲取快取統計信息"""
    logger.info("📊 快取統計請求")
    return {
        "cache_size": len(recipe_cache.cache),
        "max_size": recipe_cache.max_size,
        "usage_percent": (len(recipe_cache.cache) / recipe_cache.max_size) * 100,
        "cached_keys": list(recipe_cache.cache.keys())[:10]
    }


@app.delete("/cache/clear")
async def clear_cache():
    """清除所有快取"""
    logger.warning("🗑️ 清除快取請求")
    recipe_cache.cache.clear()
    recipe_cache.access_times.clear()
    return {"message": "快取已清除"}


@app.get("/")
async def root():
    """根路由 - API 文檔"""
    return {
        "message": "歡迎使用 Smart Fridge Chef API (進階版)",
        "docs": "/docs",
        "version": "2.0.0",
        "endpoints": {
            "health": "/health",
            "generate_recipe": "/api/generate-recipe",
            "cache_stats": "/cache/stats",
            "clear_cache": "/cache/clear"
        }
    }


# ==================== 應用啟動和關閉事件 ====================
@app.on_event("startup")
async def startup_event():
    """應用啟動時執行"""
    logger.info("🚀 Smart Fridge Chef API 啟動中...")
    logger.info(f"🌍 環境: {ENV}")
    logger.info("✅ Gemini API 已配置")
    logger.info("✅ Cloudflare 已配置")


@app.on_event("shutdown")
async def shutdown_event():
    """應用關閉時執行"""
    logger.info("👋 Smart Fridge Chef API 已關閉")


# ==================== 應用啟動 ====================
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8000,
        reload=True if ENV == "development" else False,
        log_level="info"
    )