// ==================== 全域狀態 ====================
let selectedIngredients = [];
let currentRecipeData = null;
const API_URL = 'http://localhost:8000';

// ==================== 食材操作 ====================
function addIngredient() {
    const input = document.getElementById('ingredientInput');
    const ingredient = input.value.trim();

    if (!ingredient) {
        showError('請輸入食材名稱');
        return;
    }

    if (selectedIngredients.includes(ingredient)) {
        showError('此食材已新增');
        return;
    }

    selectedIngredients.push(ingredient);
    input.value = '';
    renderIngredients();
}

// checkbox 新增食材
function addIngredientFromCheckbox(checkbox) {
    const ingredient = checkbox.value;

    if (checkbox.checked) {
        if (!selectedIngredients.includes(ingredient)) {
            selectedIngredients.push(ingredient);
        }
    } else {
        selectedIngredients = selectedIngredients.filter(
            (item) => item !== ingredient
        );
    }

    renderIngredients();
}
// 移除食材
function removeIngredient(index) {
    const removedIngredient = selectedIngredients[index];

    // 移除陣列
    selectedIngredients.splice(index, 1);

    // 同步取消 checkbox
    const checkboxes = document.querySelectorAll(
        '.ingredient-category input[type="checkbox"]'
    );

    checkboxes.forEach((cb) => {
        if (cb.value === removedIngredient) {
            cb.checked = false;
        }
    });

    renderIngredients();
}

function renderIngredients() {
    const container = document.getElementById('ingredientsContainer');
    container.innerHTML = selectedIngredients
        .map(
            (ing, idx) => `
        <div class="ingredient-tag">
            <span>${ing}</span>
            <button class="ingredient-tag-remove" onclick="removeIngredient(${idx})">✕</button>
        </div>
    `
        )
        .join('');
}

// ==================== 食材輸入框回車事件 ====================
document.addEventListener('DOMContentLoaded', function () {
    const ingredientInput = document.getElementById('ingredientInput');
    if (ingredientInput) {
        ingredientInput.addEventListener('keypress', function (event) {
            if (event.key === 'Enter') {
                addIngredient();
            }
        });
    }

    const chatInput = document.getElementById('chatInput');
    if (chatInput) {
        chatInput.addEventListener('keypress', function (event) {
            if (event.key === 'Enter') {
                sendModification();
            }
        });
    }
});

// ==================== 飲食限制 ====================
function getDietaryRestrictions() {
    const restrictions = [];

    const restrictionIds = [
        'vegetarian',
        'vegan',
        'glutenfree',
        'nospicy',
        'lowsalt',
    ];

    restrictionIds.forEach((id) => {
        const checkbox = document.getElementById(id);

        if (checkbox && checkbox.checked) {
            restrictions.push(checkbox.value);
        }
    });

    return restrictions;
}

// ==================== 取得設備 ====================
function getKitchenEquipment() {
    const equipments = [];

    const equipmentIds = [
        'stove',
        'oven',
        'microwave',
        'ricecooker',
        'slowcooker',
        'airfryer',
        'blender',
        'pressurecooker',
        'steamer',
        'grill',
    ];

    equipmentIds.forEach((id) => {
        const checkbox = document.getElementById(id);

        if (checkbox && checkbox.checked) {
            equipments.push(checkbox.value);
        }
    });

    return equipments;
}

// ==================== 取得備料備註 ====================
function getAllergenNotes() {
    const textarea = document.getElementById('allergenNotes');
    return textarea ? textarea.value.trim() : '';
}

// ==================== 構建約束 Prompt ====================
function buildConstraintPrompt() {
    const cookingTime = document.getElementById('cookingTime').value;
    const difficulty = document.getElementById('difficulty').value;
    const style = document.getElementById('style').value;
    const dietaryRestrictions = getDietaryRestrictions();
    const equipments = getKitchenEquipment();
    const allergenNotes = getAllergenNotes();

    const difficultyText = {
        easy: '簡單',
        medium: '中等',
        hard: '困難',
    }[difficulty];

    const styleText = {
        homestyle: '家常菜：簡單、溫暖、易上手',
        healthy: '健康菜：營養均衡、低脂',
        creative: '創意菜：新穎、出人意料、具開創精神',
    }[style];

    const restrictionsText = dietaryRestrictions
        .map((r) => {
            const restrictions = {
                vegetarian: '- 不含肉類',
                vegan: '- 完全素食（不含任何動物製品）',
                glutenfree: '- 無麩質',
                nospicy: '- 不辛辣',
                lowsalt: '- 低鹽',
            };
            return restrictions[r];
        })
        .join('\n') || '- 無特殊限制';

    const equipmentText =
        equipments.length > 0
            ? equipments.join('、')
            : '無特殊設備限制';

    const allergenSection = allergenNotes
        ? `[過敏與特殊備註 - ALLERGEN NOTES]\n使用者備料備註：${allergenNotes}\n- 嚴格禁止在食譜中使用上述備註中提及的過敏原或食材`
        : '[過敏與特殊備註 - ALLERGEN NOTES]\n- 無特殊備註';

    return `你是一位創意主廚，擅長用有限食材創作美味料理。

[必要條件 - MUST HAVE]
- 必須使用這些食材：${selectedIngredients.join(', ')}
- 料理時間：${cookingTime}分鐘以內
- 難度等級：${difficultyText}

[飲食限制 - CONSTRAINTS]
${restrictionsText}

[可用設備 - EQUIPMENT]
${equipmentText}

[料理風格 - STYLE]
${styleText}

[食品安全 - FOOD SAFETY]
- 必須嚴格確認所有食材搭配不存在食物相剋問題（例如：螃蟹與柿子同食、牛奶與濃茶同食等）
- 若輸入食材中有相剋組合，請在食譜中調整使用方式或替換其中一種食材
- 確保所有食材搭配安全健康，食用後不會引起腸胃不適或過敏反應

${allergenSection}

[輸出格式 - OUTPUT FORMAT]
請只輸出合法 JSON，不要 markdown，不要 \`\`\`，不要任何文字，所有 JSON 必須完整閉合，不可截斷，結構如下：
{
    "dishName": "創意料理名稱",
    "explanation": "為什麼這些食材能搭配的邏輯（50字內）",
    "ingredients": [
        { "name": "食材名", "amount": "用量", "notes": "備註" }
    ],
    "steps": [
        "步驟1詳細說明",
        "步驟2詳細說明"
    ],
    "tips": "料理建議與替代食材（100字內）",
    "nutritionHighlight": "營養亮點"
}`;
}

// ==================== 生成食譜 ====================
async function generateRecipe() {
    // 驗證輸入
    if (selectedIngredients.length === 0) {
        showError('請至少輸入一種食材');
        return;
    }

    hideError();
    showLoading();

    try {
        const payload = {
            ingredients: selectedIngredients,
            dietary_restrictions: getDietaryRestrictions(),
            kitchen_equipment: getKitchenEquipment(),
            cooking_time: parseInt(document.getElementById('cookingTime').value),
            difficulty: document.getElementById('difficulty').value,
            style: document.getElementById('style').value,
            constraint_prompt: buildConstraintPrompt(),
        };

        console.log('發送請求到後端:', payload);

        const response = await fetch(`${API_URL}/api/generate-recipe`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify(payload),
        });

        if (!response.ok) {
            const errorData = await response.json();
            throw new Error(errorData.detail || '食譜生成失敗，請稍後重試');
        }

        const data = await response.json();
        hideLoading();
        displayRecipe(data);
    } catch (error) {
        hideLoading();
        console.error('錯誤:', error);
        showError(error.message || '發生錯誤，請確保後端服務已啟動');
    }
}

// ==================== 更新食譜顯示內容（可重複呼叫）====================
function updateRecipeDisplay(data) {
    document.getElementById('dishName').textContent = data.recipe.dishName;
    document.getElementById('dishExplanation').textContent = data.recipe.explanation;

    const dishImage = document.getElementById('dishImage');
    if (data.image_url) {
        dishImage.src = data.image_url;
        dishImage.style.display = 'block';
        dishImage.onerror = function () {
            this.style.display = 'none';
        };
    } else {
        dishImage.style.display = 'none';
    }

    document.getElementById('ingredientsList').innerHTML = data.recipe.ingredients
        .map(
            (ing) => `
        <li>
            <span class="ingredient-name">${ing.name}</span>
            <br />
            <span class="ingredient-amount">用量：${ing.amount}</span>
            ${ing.notes ? `<br /><span class="ingredient-amount">備註：${ing.notes}</span>` : ''}
        </li>
    `
        )
        .join('');

    document.getElementById('stepsList').innerHTML = data.recipe.steps
        .map((step) => `<li>${step}</li>`)
        .join('');

    document.getElementById('tipsText').textContent = data.recipe.tips;
    document.getElementById('nutritionText').textContent = data.recipe.nutritionHighlight;
}

// ==================== 顯示食譜結果 ====================
function displayRecipe(data) {
    currentRecipeData = data;
    updateRecipeDisplay(data);

    // 清空聊天紀錄
    document.getElementById('chatHistory').innerHTML = '';

    // 顯示結果頁面
    document.getElementById('inputSection').style.display = 'none';
    document.getElementById('resultSection').classList.add('show');

    window.scrollTo(0, 0);
}

// ==================== 對話修改食譜 ====================
function appendChatMessage(role, text) {
    const history = document.getElementById('chatHistory');
    const msg = document.createElement('div');
    msg.className = `chat-message ${role}`;
    msg.textContent = text;
    history.appendChild(msg);
    history.scrollTop = history.scrollHeight;
}

async function sendModification() {
    const input = document.getElementById('chatInput');
    const message = input.value.trim();
    if (!message) return;
    if (!currentRecipeData) return;

    input.value = '';
    appendChatMessage('user', message);

    const btn = document.getElementById('chatSendBtn');
    btn.disabled = true;
    btn.textContent = '修改中...';

    try {
        const response = await fetch(`${API_URL}/api/modify-recipe`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                current_recipe: currentRecipeData.recipe,
                modification_request: message,
                ingredients: selectedIngredients,
                dietary_notes: getAllergenNotes(),
            }),
        });

        if (!response.ok) {
            const errorData = await response.json();
            throw new Error(errorData.detail || '修改失敗');
        }

        const data = await response.json();
        currentRecipeData = data;
        updateRecipeDisplay(data);
        appendChatMessage('ai', `已更新食譜：${data.recipe.dishName}`);
        window.scrollTo(0, 0);

    } catch (error) {
        appendChatMessage('ai', `修改失敗：${error.message}`);
    } finally {
        btn.disabled = false;
        btn.textContent = '送出';
    }
}

// ==================== 重置並返回 ====================
function resetRecipe() {
    document.getElementById('inputSection').style.display = 'block';
    document.getElementById('resultSection').classList.remove('show');
    window.scrollTo(0, 0);
}

// ==================== 保存到記事本 ====================
function saveScratchpad() {
    const dishName = document.getElementById('dishName').textContent;
    const recipeHTML = document.getElementById('resultSection').innerHTML;

    const style = document.createElement('style');
    style.textContent = `
        body {
            font-family: Arial, sans-serif;
            padding: 20px;
            line-height: 1.6;
        }
        .dish-name { font-size: 24px; font-weight: bold; margin-bottom: 10px; }
        .recipe-section-title { font-size: 18px; font-weight: bold; margin-top: 20px; }
        li { margin-bottom: 10px; }
    `;

    const printWindow = window.open('', '', 'height=600,width=800');
    printWindow.document.write(
        `<!DOCTYPE html><html><head><title>${dishName}</title>${style.outerHTML}</head><body>${recipeHTML}</body></html>`
    );
    printWindow.document.close();
    printWindow.print();
}

// ==================== 錯誤提示 ====================
function showError(message) {
    const errorDiv = document.getElementById('errorMessage');
    const errorText = document.getElementById('errorText');
    errorText.textContent = message;
    errorDiv.classList.add('show');
}

function hideError() {
    const errorDiv = document.getElementById('errorMessage');
    errorDiv.classList.remove('show');
}

// ==================== 載入屏幕 ====================
function showLoading() {
    document.getElementById('loadingScreen').classList.add('show');
}

function hideLoading() {
    document.getElementById('loadingScreen').classList.remove('show');
}