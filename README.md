# Smart Fridge Chef — AI 剩食創意主廚

輸入手邊食材，搭配飲食偏好、可用設備與備料備註，產生料理建議，並透過對話調整食譜的個人作品。

前端採用 HTML、CSS 與原生 JavaScript，後端以 FastAPI 串接 Gemini 文字生成及 Cloudflare Workers AI 圖像生成。未使用資料庫，食譜快取僅保留在後端程序記憶體。

## 系統功能

- 手動輸入食材，或從分類清單勾選。
- 選擇料理時間、難度、風格、飲食限制與廚房設備。
- 加入過敏原或不想使用食材的文字備註。
- 生成包含菜名、食材用量、步驟、料理建議與營養亮點的食譜。
- 根據菜名與食材嘗試生成料理示意圖；圖像失敗時仍可回傳食譜。
- 以自然語言要求修改目前食譜。
- 提供記憶體快取、健康檢查與 FastAPI 互動式 API 文件。

AI 內容僅供料理靈感參考，備註是透過提示詞傳送給模型，未實作獨立的過敏原或食品安全驗證。料理圖片為生成示意圖，營養亮點也不是實際營養計算結果。

## 使用技術

| 項目 | 實際使用 |
| --- | --- |
| 前端 | HTML、CSS、Vanilla JavaScript、Fetch API |
| 後端 | Python、FastAPI、Uvicorn、Pydantic |
| 外部請求 | httpx 非同步 HTTP 客戶端 |
| 環境設定 | python-dotenv |
| 食譜模型 | 程式設定為 `gemini-2.5-flash` |
| 圖像模型 | 程式設定為 Cloudflare `@cf/bytedance/stable-diffusion-xl-lightning` |
| 快取 | 自訂記憶體快取，依最近存取時間淘汰，上限 100 筆 |

依賴版本列於 [requirements.txt](requirements.txt)，其中也列有 aiofiles；目前主程式未直接使用它。以上模型名稱描述目前程式設定，未驗證供應商當下的可用性、額度或價格。

## 專案架構

```text
smart-fridge-chef/
├── README.md
├── .gitignore
├── .env.example             # 可公開設定範例
├── main.py                  # FastAPI、資料模型、AI 客戶端與快取
├── index.html               # 前端頁面
├── app.js                   # 食材操作、提示詞、API 請求與食譜顯示
├── style.css                # 前端樣式
└── requirements.txt         # Python 依賴版本
```

實際 `.env`、虛擬環境與 Python 編譯快取由 `.gitignore` 排除。

## 安裝與啟動

### 1. 安裝依賴

建議以 Python 3.11 建立環境；目前專案的既有虛擬環境以 Python 3.11 建置，未驗證所有 Python 版本。

在專案根目錄開啟終端機：

```bash
python -m venv venv
```

Windows PowerShell：

```powershell
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

若 PowerShell 不允許啟用腳本，可直接執行：

```powershell
.\venv\Scripts\python.exe -m pip install -r requirements.txt
```

macOS / Linux：

```bash
source venv/bin/activate
python -m pip install -r requirements.txt
```

### 2. 設定環境變數

Windows PowerShell：

```powershell
Copy-Item .env.example .env
```

macOS / Linux：

```bash
cp .env.example .env
```

若已經有 `.env`，請編輯原檔，避免覆蓋自己的設定。填入自己有權使用的憑證：

```dotenv
GEMINI_API_KEY=replace_with_your_gemini_api_key
CLOUDFLARE_API_TOKEN=replace_with_your_cloudflare_api_token
CLOUDFLARE_ACCOUNT_ID=replace_with_your_cloudflare_account_id
ENV=development
```

三項 AI 設定皆為必填，後端在載入時會檢查是否為空。真實憑證只放在 `.env`，不可放進前端或 README。

### 3. 啟動後端

在專案根目錄執行，並保持終端機開啟：

```bash
python -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

Windows 若未啟用虛擬環境，可將 `python` 換成 `.\venv\Scripts\python.exe`。

- 健康檢查：`http://localhost:8000/health`
- API 互動文件：`http://localhost:8000/docs`

健康檢查僅回報程序與快取狀態，不會驗證外部 AI 憑證。根路徑回傳 API 資訊，後端沒有提供前端頁面。

### 4. 開啟前端

本機使用時，直接在瀏覽器開啟 `index.html`。前端固定連接 `http://localhost:8000`，後端需保持運作；目前開發環境 CORS 允許所有來源。

不要將整個專案根目錄直接設為公開靜態網站目錄，因為其中有 `.env`。若另建靜態伺服器或部署前端，僅提供 `index.html`、`app.js` 與 `style.css`。

## 使用方式

1. 新增或勾選食材。
2. 設定時間、風格、難度與偏好，視需要填寫備註。
3. 點擊生成食譜，等待外部服務回應。
4. 查看食材用量、步驟、建議與生成圖片。
5. 在修改對話輸入需求，例如「改成不辣的版本」。

生成時間及成功率取決於外部 API 狀態、網路與額度，本專案未提供效能保證。使用者輸入及目前食譜會傳送給外部 AI 服務，請勿輸入私人或機密資料。

## API

| 方法 | 路徑 | 用途 |
| --- | --- | --- |
| GET | `/` | API 資訊 |
| GET | `/health` | 程序與快取狀態 |
| GET | `/docs` | Swagger 互動文件 |
| POST | `/api/generate-recipe` | 生成食譜及嘗試生成圖片 |
| POST | `/api/modify-recipe` | 修改目前食譜及嘗試生成圖片 |
| GET | `/cache/stats` | 快取用量 |
| DELETE | `/cache/clear` | 清除記憶體快取 |

生成食譜的 JSON request body 範例：

```json
{
  "ingredients": ["雞蛋", "高麗菜"],
  "dietary_restrictions": [],
  "kitchen_equipment": ["平底鍋"],
  "cooking_time": 20,
  "difficulty": "easy",
  "style": "homestyle",
  "constraint_prompt": "請以雞蛋和高麗菜設計一道20分鐘內完成的家常菜，只輸出包含dishName、ingredients、steps、tips、nutritionHighlight的合法JSON。",
  "use_cache": false
}
```

實際文字生成使用 `constraint_prompt`，前端會將選項整理進提示詞；只改其他欄位不會自動重建提示詞。

## 已知限制與公開說明

- 快取鍵未包含 `cooking_time` 或 `constraint_prompt`，不同時間或備註可能命中同一食譜；前端未指定 `use_cache`，因此會使用後端預設的快取。直接呼叫 API 如需套用新條件，請設 `use_cache=false`。
- 快取僅保存食譜，不保存圖片；快取命中時不會回傳原本圖片。重啟程序後快取會清空。
- 食譜與圖片依序生成，未實作平行生成、登入、速率限制或持久化食譜收藏。
- 正式部署需調整 `app.js` 的 API 位址及後端 CORS；`ENV=production` 目前使用的網域仍是程式佔位值。GitHub Pages 只能承載前端，不能執行 Python 後端。
- API 沒有驗證身分，對外開放可能讓他人消耗你的 AI 額度；快取管理 API 也沒有額外權限保護。
- 正式部署前仍需補強輸出轉義、錯誤訊息與日誌遮罩，避免腳本注入及敏感資訊外洩。
- 尚未提供 LICENSE，未宣告開源授權；未宣稱完成正式部署或效能測試。


