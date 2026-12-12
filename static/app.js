// KHIS Text-to-SQL Agent Chatbot Client Script

let cumulativeCost = {
  krw: 0,
  usd: 0,
  tokens: 0,
  calls: 0,
};

const elements = {
  chatForm: document.getElementById('chatForm'),
  userInput: document.getElementById('userInput'),
  btnSend: document.getElementById('btnSend'),
  sendSpinner: document.getElementById('sendSpinner'),
  messagesContainer: document.getElementById('messagesContainer'),
  welcomeCard: document.getElementById('welcomeCard'),
  statusDot: document.getElementById('statusDot'),
  modelName: document.getElementById('modelName'),
  selectThinking: document.getElementById('selectThinking'),
  selectRetries: document.getElementById('selectRetries'),
  cumCostKrw: document.getElementById('cumCostKrw'),
  cumCostUsd: document.getElementById('cumCostUsd'),
  cumTokens: document.getElementById('cumTokens'),
  cumCalls: document.getElementById('cumCalls'),
  btnResetCost: document.getElementById('btnResetCost'),
  btnClearChat: document.getElementById('btnClearChat'),
};

// 1. 초기 헬스체크 및 상태 로드
async function checkHealth() {
  try {
    const res = await fetch('/health');
    if (!res.ok) throw new Error('Health check failed');
    const data = await res.json();
    elements.statusDot.className = 'status-indicator online';
    elements.modelName.textContent = data.model || '온라인 (Connected)';
  } catch (err) {
    elements.statusDot.className = 'status-indicator offline';
    elements.modelName.textContent = '오프라인 (연결 불가)';
  }
}

// 2. 텍스트영역 자동 높이 조절
elements.userInput.addEventListener('input', function () {
  this.style.height = 'auto';
  this.style.height = Math.min(this.scrollHeight, 140) + 'px';
});

// Enter 키로 전송 (Shift+Enter는 줄바꿈)
elements.userInput.addEventListener('keydown', function (e) {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault();
    elements.chatForm.dispatchEvent(new Event('submit'));
  }
});

// 3. 메시지 전송 및 에이전트 호출
elements.chatForm.addEventListener('submit', async function (e) {
  e.preventDefault();
  const text = elements.userInput.value.trim();
  if (!text) return;

  if (elements.welcomeCard) {
    elements.welcomeCard.style.display = 'none';
  }

  // 사용자 메시지 렌더링
  appendUserMessage(text);
  elements.userInput.value = '';
  elements.userInput.style.height = 'auto';

  // 로딩 인디케이터 표시
  setLoading(true);
  const loadingRow = appendLoadingIndicator();

  const thinkingLevel = elements.selectThinking.value || null;
  const maxRetries = parseInt(elements.selectRetries.value, 10) || 3;

  try {
    const response = await fetch('/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        question: text,
        thinking_level: thinkingLevel,
        max_retries: maxRetries,
      }),
    });

    if (!response.ok) {
      const errData = await response.json().catch(() => ({}));
      throw new Error(errData.detail || `서버 에러 (${response.status})`);
    }

    const data = await response.json();
    loadingRow.remove();
    appendBotResponse(data);
    updateCumulativeCost(data.cost);
  } catch (err) {
    loadingRow.remove();
    appendErrorResponse(err.message);
  } finally {
    setLoading(false);
    scrollToBottom();
  }
});

function setLoading(isLoading) {
  elements.btnSend.disabled = isLoading;
  if (isLoading) {
    elements.sendSpinner.classList.remove('hidden');
    elements.btnSend.querySelector('.btn-text').classList.add('hidden');
  } else {
    elements.sendSpinner.classList.add('hidden');
    elements.btnSend.querySelector('.btn-text').classList.remove('hidden');
    elements.userInput.focus();
  }
}

// 4. 메시지 렌더링 함수들
function appendUserMessage(text) {
  const row = document.createElement('div');
  row.className = 'msg-row user';
  row.innerHTML = `
    <div class="avatar">👤</div>
    <div class="msg-bubble">
      <div class="msg-text">${escapeHtml(text)}</div>
    </div>
  `;
  elements.messagesContainer.appendChild(row);
  scrollToBottom();
}

function appendLoadingIndicator() {
  const row = document.createElement('div');
  row.className = 'msg-row bot';
  row.innerHTML = `
    <div class="avatar">🩺</div>
    <div class="msg-bubble">
      <div class="loading-dots">
        <span></span><span></span><span></span>
      </div>
    </div>
  `;
  elements.messagesContainer.appendChild(row);
  scrollToBottom();
  return row;
}

function appendErrorResponse(errMsg) {
  const row = document.createElement('div');
  row.className = 'msg-row bot';
  row.innerHTML = `
    <div class="avatar">⚠️</div>
    <div class="msg-bubble" style="border-left: 4px solid var(--danger);">
      <div class="msg-text" style="color: var(--danger);">
        <strong>오류가 발생했습니다:</strong><br>${escapeHtml(errMsg)}
      </div>
    </div>
  `;
  elements.messagesContainer.appendChild(row);
  scrollToBottom();
}

function appendBotResponse(data) {
  const row = document.createElement('div');
  row.className = 'msg-row bot';

  const isSafe = data.is_safe;
  const isValid = data.is_valid;
  const cost = data.cost || {};

  // 결과 테이블 HTML 생성
  let tableHtml = '';
  if (data.query_result && Array.isArray(data.query_result) && data.query_result.length > 0) {
    const keys = Object.keys(data.query_result[0]);
    tableHtml = `
      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr>${keys.map((k) => `<th>${escapeHtml(k)}</th>`).join('')}</tr>
          </thead>
          <tbody>
            ${data.query_result
              .slice(0, 20)
              .map(
                (row) => `
              <tr>${keys.map((k) => `<td>${escapeHtml(String(row[k] ?? ''))}</td>`).join('')}</tr>
            `
              )
              .join('')}
          </tbody>
        </table>
      </div>
      ${data.query_result.length > 20 ? `<div style="font-size:0.75rem;color:var(--text-muted);margin-top:4px;">* 상위 20개 행만 표시되었습니다. (전체 ${data.query_result.length}행)</div>` : ''}
    `;
  }

  // 인스펙터 아코디언 내용 구성
  const inspectorHtml = `
    <div class="inspector-card">
      <button type="button" class="inspector-toggle" onclick="toggleInspector(this)">
        <span>🔍 에이전트 실행 상세 분석 (보안 · 검증 · 토큰 · 비용)</span>
        <span class="toggle-arrow">▼</span>
      </button>
      <div class="inspector-body">
        <!-- 뱃지 행 -->
        <div class="badge-row">
          <span class="pill-badge ${isSafe ? 'safe' : 'danger'}">
            ${isSafe ? '🛡️ 보안 통과' : '🚨 보안 차단'}
          </span>
          <span class="pill-badge ${isValid ? 'valid' : 'retry'}">
            ${isValid ? '✅ 스키마 검증 통과' : '⚠️ 검증 반려'}
          </span>
          <span class="pill-badge retry">
            🔄 자가 치유(수정): ${data.retry_count || 0}회
          </span>
        </div>

        <!-- 보안 및 검증 사유 -->
        ${
          data.safety_reason
            ? `<div style="font-size:0.8rem;color:var(--text-muted);"><strong>보안 진단:</strong> ${escapeHtml(data.safety_reason)}</div>`
            : ''
        }
        ${
          data.validation_reason
            ? `<div style="font-size:0.8rem;color:var(--text-muted);"><strong>검증 소견:</strong> ${escapeHtml(data.validation_reason)}</div>`
            : ''
        }

        <!-- 생성된 SQL -->
        ${
          data.sql
            ? `
          <div class="sql-box">
            <div class="sql-header">
              <span>생성된 PostgreSQL 쿼리</span>
              <button class="btn-copy" onclick="copySql(this, \`${escapeJsString(data.sql)}\`)">복사</button>
            </div>
            <pre class="sql-code"><code>${escapeHtml(data.sql)}</code></pre>
          </div>
        `
            : ''
        }

        <!-- DB 조회 테이블 -->
        ${tableHtml}

        <!-- 비용 및 토큰 칩 -->
        <div class="cost-chips">
          <div class="chip-item">호출: <strong>${cost.llm_calls || 0}회</strong></div>
          <div class="chip-item">입력: <strong>${(cost.input_tokens || 0).toLocaleString()}</strong></div>
          <div class="chip-item">캐시읽기: <strong>${(cost.cached_tokens || 0).toLocaleString()}</strong></div>
          <div class="chip-item">출력: <strong>${(cost.output_tokens || 0).toLocaleString()}</strong></div>
          <div class="chip-item">비용: <strong>${(cost.cost_krw || 0).toFixed(2)}원</strong> ($${(cost.cost_usd || 0).toFixed(6)})</div>
          <div class="chip-item">시간: <strong>${cost.elapsed_seconds || 0}초</strong></div>
        </div>
      </div>
    </div>
  `;

  row.innerHTML = `
    <div class="avatar">🩺</div>
    <div class="msg-bubble">
      <div class="msg-text">${formatAnswer(data.answer)}</div>
      ${inspectorHtml}
    </div>
  `;

  elements.messagesContainer.appendChild(row);
  scrollToBottom();
}

// 5. 누적 비용 업데이트
function updateCumulativeCost(cost) {
  if (!cost) return;
  cumulativeCost.krw += cost.cost_krw || 0;
  cumulativeCost.usd += cost.cost_usd || 0;
  cumulativeCost.tokens += cost.total_tokens || 0;
  cumulativeCost.calls += cost.llm_calls || 0;

  elements.cumCostKrw.textContent = cumulativeCost.krw.toFixed(2) + ' 원';
  elements.cumCostUsd.textContent = '$' + cumulativeCost.usd.toFixed(6);
  elements.cumTokens.textContent = cumulativeCost.tokens.toLocaleString() + ' 개';
  elements.cumCalls.textContent = cumulativeCost.calls + ' 회';
}

// 누적 비용 초기화
elements.btnResetCost.addEventListener('click', function () {
  cumulativeCost = { krw: 0, usd: 0, tokens: 0, calls: 0 };
  elements.cumCostKrw.textContent = '0.00 원';
  elements.cumCostUsd.textContent = '$0.000000';
  elements.cumTokens.textContent = '0 개';
  elements.cumCalls.textContent = '0 회';
});

// 대화 내역 초기화
elements.btnClearChat.addEventListener('click', function () {
  elements.messagesContainer.innerHTML = '';
  if (elements.welcomeCard) {
    elements.welcomeCard.style.display = 'block';
    elements.messagesContainer.appendChild(elements.welcomeCard);
  }
});

// 추천 질문 클릭 시 자동 입력 및 전송
document.querySelectorAll('.btn-prompt').forEach((btn) => {
  btn.addEventListener('click', function () {
    const query = this.getAttribute('data-query');
    if (!query) return;
    elements.userInput.value = query;
    elements.userInput.style.height = 'auto';
    elements.chatForm.dispatchEvent(new Event('submit'));
  });
});

// 인스펙터 토글
window.toggleInspector = function (btn) {
  btn.classList.toggle('open');
  const body = btn.nextElementSibling;
  if (body) {
    body.classList.toggle('open');
  }
};

// SQL 복사 기능
window.copySql = function (btn, sqlText) {
  navigator.clipboard.writeText(sqlText).then(() => {
    const originalText = btn.textContent;
    btn.textContent = '복사됨!';
    setTimeout(() => {
      btn.textContent = originalText;
    }, 1500);
  });
};

function scrollToBottom() {
  elements.messagesContainer.scrollTop = elements.messagesContainer.scrollHeight;
}

function escapeHtml(str) {
  if (typeof str !== 'string') return '';
  return str
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#039;');
}

function escapeJsString(str) {
  return str.replace(/\\/g, '\\\\').replace(/`/g, '\\`').replace(/\$/g, '\\$');
}

function formatAnswer(text) {
  if (!text) return '';
  // 줄바꿈 및 볼드 마크다운 기본 변환
  const escaped = escapeHtml(text);
  return escaped.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
}

// 초기 실행
checkHealth();

