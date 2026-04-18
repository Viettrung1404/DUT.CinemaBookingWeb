/**
 * CinemaX AI Chatbot — Floating Widget JavaScript
 * Controls the chat widget: toggle, send messages, render responses.
 */
(function () {
  'use strict';

  const API_URL = '/chatbot/api/chat/';
  const HISTORY_URL = '/chatbot/api/history/';
  const SESSION_KEY_STORAGE = 'cinemaxChatSession';

  let isOpen = false;
  let isSending = false;
  let sessionKey = localStorage.getItem(SESSION_KEY_STORAGE) || '';

  // ── Build DOM ──

  function createWidget() {
    // Bubble button
    const bubble = document.createElement('button');
    bubble.className = 'chatbot-bubble';
    bubble.id = 'chatbot-bubble';
    bubble.title = 'Chat với CinemaX';
    bubble.innerHTML = `
      <svg viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
        <path d="M20 2H4c-1.1 0-2 .9-2 2v18l4-4h14c1.1 0 2-.9 2-2V4c0-1.1-.9-2-2-2zm0 14H6l-2 2V4h16v12z"/>
      </svg>`;

    // Panel
    const panel = document.createElement('div');
    panel.className = 'chatbot-panel';
    panel.id = 'chatbot-panel';
    panel.innerHTML = `
      <div class="chatbot-header">
        <div class="chatbot-header-info">
          <div class="chatbot-avatar">🎬</div>
          <div class="chatbot-header-text">
            <h3>CinemaX Assistant</h3>
            <span>Online</span>
          </div>
        </div>
        <div class="chatbot-header-actions">
          <button id="chatbot-clear" title="Xoá hội thoại">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M3 6h18M19 6v14a2 2 0 01-2 2H7a2 2 0 01-2-2V6m3 0V4a2 2 0 012-2h4a2 2 0 012 2v2"/>
            </svg>
          </button>
          <button id="chatbot-close" title="Đóng">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M18 6L6 18M6 6l12 12"/>
            </svg>
          </button>
        </div>
      </div>
      <div class="chatbot-messages" id="chatbot-messages"></div>
      <div class="chatbot-input">
        <input type="text" id="chatbot-input" placeholder="Nhập câu hỏi..." autocomplete="off" />
        <button id="chatbot-send" title="Gửi">
          <svg viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
            <path d="M2.01 21L23 12 2.01 3 2 10l15 2-15 2z"/>
          </svg>
        </button>
      </div>`;

    document.body.appendChild(panel);
    document.body.appendChild(bubble);

    // Events
    bubble.addEventListener('click', togglePanel);
    document.getElementById('chatbot-close').addEventListener('click', togglePanel);
    document.getElementById('chatbot-clear').addEventListener('click', clearChat);
    document.getElementById('chatbot-send').addEventListener('click', sendMessage);
    document.getElementById('chatbot-input').addEventListener('keydown', (e) => {
      if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        sendMessage();
      }
    });

    // Welcome message
    const welcomeReplies = [
      { text: 'Phim đang chiếu', type: 'send' },
      { text: 'Phim sắp chiếu', type: 'send' },
      { text: 'Giá vé', type: 'send' },
    ];
    if (!sessionKey) {
      addBotMessage(
        '👋 Xin chào! Tôi là trợ lý CinemaX.\n' +
        'Tôi có thể giúp bạn tìm phim, xem lịch chiếu, giá vé và nhiều hơn nữa!\n\n' +
        '💡 Hãy thử hỏi tôi nhé!',
        welcomeReplies
      );
    } else {
      loadHistory();
    }
  }

  // ── Toggle Panel ──

  function togglePanel() {
    isOpen = !isOpen;
    const panel = document.getElementById('chatbot-panel');
    const bubble = document.getElementById('chatbot-bubble');

    panel.classList.toggle('open', isOpen);
    bubble.classList.toggle('open', isOpen);

    if (isOpen) {
      setTimeout(() => {
        document.getElementById('chatbot-input').focus();
        scrollToBottom();
      }, 300);
    }
  }

  // ── Send Message ──

  async function sendMessage() {
    if (isSending) return;

    const input = document.getElementById('chatbot-input');
    const text = input.value.trim();
    if (!text) return;

    input.value = '';
    isSending = true;
    setSendButtonState(false);

    // Add user message
    addUserMessage(text);
    // Show typing
    showTyping();

    try {
      const resp = await fetch(API_URL, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          message: text,
          session_key: sessionKey,
        }),
      });

      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);

      const data = await resp.json();

      // Save session
      if (data.session_key) {
        sessionKey = data.session_key;
        localStorage.setItem(SESSION_KEY_STORAGE, sessionKey);
      }

      hideTyping();
      addBotMessage(data.message, data.quick_replies, data.action_url, data.showtimes);
    } catch (err) {
      hideTyping();
      addBotMessage('❌ Có lỗi xảy ra, vui lòng thử lại sau.');
      console.error('Chatbot error:', err);
    } finally {
      isSending = false;
      setSendButtonState(true);
      document.getElementById('chatbot-input').focus();
    }
  }

  // ── Render Messages ──

  function addUserMessage(text) {
    const container = document.getElementById('chatbot-messages');
    const msg = document.createElement('div');
    msg.className = 'chat-msg user';
    msg.innerHTML = `
      <div class="chat-msg-avatar">👤</div>
      <div class="chat-msg-content">${escapeHtml(text)}</div>`;
    container.appendChild(msg);
    scrollToBottom();
  }

  function addBotMessage(text, quickReplies, actionUrl, showtimes, options) {
    const opts = options || {};
    const container = document.getElementById('chatbot-messages');

    // Message bubble
    const msg = document.createElement('div');
    msg.className = 'chat-msg bot';
    msg.innerHTML = `
      <div class="chat-msg-avatar">🎬</div>
      <div class="chat-msg-content">${formatMessage(text)}</div>`;
    container.appendChild(msg);

    // Showtime list with booking buttons (lazy render for history)
    if (Array.isArray(showtimes) && showtimes.length > 0) {
      if (opts.deferShowtimes) {
        const toggle = document.createElement('button');
        toggle.className = 'chat-showtimes-toggle';
        toggle.innerHTML = '<span class="chat-showtimes-label">Suất chiếu</span><span class="chat-showtimes-arrows">↓↓</span>';
        toggle.addEventListener('click', () => {
          toggle.remove();
          container.appendChild(buildShowtimeList(showtimes));
          scrollToBottom();
        });
        container.appendChild(toggle);
      } else {
        container.appendChild(buildShowtimeList(showtimes));
      }
    }

    // Action URL
    if (actionUrl) {
      const actionDiv = document.createElement('div');
      actionDiv.style.paddingLeft = '36px';
      actionDiv.innerHTML = `
        <a href="${escapeHtml(actionUrl)}" class="chat-action-btn">
          🎟️ Đặt vé ngay →
        </a>`;
      container.appendChild(actionDiv);
    }

    // Quick replies — hỗ trợ cả string (legacy) và object {text, type, select}
    if (quickReplies && quickReplies.length > 0) {
      const qr = document.createElement('div');
      qr.className = 'chat-quick-replies';

      quickReplies.forEach(item => {
        // Hỗ trợ cả string (từ loadHistory) và object (từ API mới)
        const replyText = typeof item === 'string' ? item : item.text;
        const replyType = typeof item === 'string' ? 'send' : (item.type || 'send');
        const selectText = typeof item === 'object' ? item.select : null;

        const btn = document.createElement('button');
        btn.className = 'chat-quick-btn';
        btn.textContent = replyText;

        // Template type: icon chỉ ra cần nhập thêm
        if (replyType === 'template') {
          btn.classList.add('chat-quick-btn--template');
          btn.title = 'Nhấn để điền mẫu, nhập tên phim rồi gửi';
        }

        btn.addEventListener('click', () => {
          qr.remove();
          const input = document.getElementById('chatbot-input');

          if (replyType === 'template' && selectText) {
            // Điền input và bôi đen phần placeholder
            input.value = replyText;
            input.focus();

            // Tìm vị trí placeholder và select nó
            const startIdx = replyText.indexOf(selectText);
            if (startIdx !== -1) {
              // Dùng setTimeout để đảm bảo focus xong mới select
              setTimeout(() => {
                input.setSelectionRange(startIdx, startIdx + selectText.length);
              }, 50);
            }
          } else {
            // Send ngay
            input.value = replyText;
            sendMessage();
          }
        });

        qr.appendChild(btn);
      });

      container.appendChild(qr);
    }

    scrollToBottom();
  }

  // ── Typing Indicator ──

  function showTyping() {
    const container = document.getElementById('chatbot-messages');
    // Remove existing
    hideTyping();

    const typing = document.createElement('div');
    typing.className = 'chat-typing';
    typing.id = 'chatbot-typing';
    typing.innerHTML = `
      <div class="chat-msg-avatar" style="background:linear-gradient(135deg,var(--chat-primary),var(--chat-primary-dark));width:28px;height:28px;border-radius:50%;display:flex;align-items:center;justify-content:center;font-size:14px;">🎬</div>
      <div class="chat-typing-dots">
        <span></span><span></span><span></span>
      </div>`;
    container.appendChild(typing);
    scrollToBottom();
  }

  function hideTyping() {
    const el = document.getElementById('chatbot-typing');
    if (el) el.remove();
  }

  // ── Load History ──

  async function loadHistory() {
    if (!sessionKey) return;

    const defaultReplies = [
      { text: 'Phim đang chiếu', type: 'send' },
      { text: 'Phim sắp chiếu', type: 'send' },
      { text: 'Giá vé', type: 'send' },
    ];

    try {
      const resp = await fetch(`${HISTORY_URL}?session_key=${sessionKey}`);
      if (!resp.ok) return;

      const data = await resp.json();
      const messages = data.messages || [];

      if (messages.length === 0) {
        addBotMessage(
          '👋 Xin chào! Tôi là trợ lý CinemaX.\nHãy hỏi tôi về phim, lịch chiếu, giá vé nhé!',
          defaultReplies
        );
        return;
      }

      messages.forEach(m => {
        if (m.role === 'user') addUserMessage(m.content);
        else addBotMessage(m.content, null, null, m.showtimes, { deferShowtimes: true });
      });

      // Add quick replies for last bot message
      const lastMsg = messages.filter(m => m.role === 'bot').pop();
      if (lastMsg) {
        const container = document.getElementById('chatbot-messages');
        const qr = document.createElement('div');
        qr.className = 'chat-quick-replies';
        defaultReplies.forEach(item => {
          const btn = document.createElement('button');
          btn.className = 'chat-quick-btn';
          btn.textContent = item.text;
          btn.addEventListener('click', () => {
            qr.remove();
            document.getElementById('chatbot-input').value = item.text;
            sendMessage();
          });
          qr.appendChild(btn);
        });
        container.appendChild(qr);
      }
    } catch (err) {
      console.error('Failed to load chat history:', err);
      addBotMessage(
        '👋 Xin chào! Tôi là trợ lý CinemaX.\nHãy hỏi tôi bất cứ điều gì!',
        defaultReplies
      );
    }
  }

  // ── Clear Chat ──

  function clearChat() {
    const container = document.getElementById('chatbot-messages');
    container.innerHTML = '';
    sessionKey = '';
    localStorage.removeItem(SESSION_KEY_STORAGE);
    addBotMessage(
      '🗑️ Đã xoá hội thoại.\n👋 Xin chào lại! Tôi có thể giúp gì cho bạn?',
      [
        { text: 'Phim đang chiếu', type: 'send' },
        { text: 'Phim sắp chiếu', type: 'send' },
        { text: 'Giá vé', type: 'send' },
      ]
    );
  }

  // ── Helpers ──

  function scrollToBottom() {
    const container = document.getElementById('chatbot-messages');
    setTimeout(() => {
      container.scrollTop = container.scrollHeight;
    }, 50);
  }

  function setSendButtonState(enabled) {
    document.getElementById('chatbot-send').disabled = !enabled;
  }

  function buildShowtimeList(showtimes) {
    const list = document.createElement('div');
    list.className = 'chat-showtimes';

    const groups = showtimes.reduce((acc, item) => {
      const key = item.city || 'Khác';
      if (!acc[key]) acc[key] = [];
      acc[key].push(item);
      return acc;
    }, {});

    Object.keys(groups).forEach((city) => {
      const header = document.createElement('div');
      header.className = 'chat-showtime-city';
      header.textContent = city;
      list.appendChild(header);

      groups[city].forEach((s) => {
        const item = document.createElement('div');
        item.className = 'chat-showtime-item';

        const price = typeof s.base_price === 'number'
          ? `${s.base_price.toLocaleString('vi-VN')}đ`
          : '';
        const availableSeats = typeof s.available_seats === 'number'
          ? `${s.available_seats} ghế trống`
          : '';

        item.innerHTML = `
        <div class="chat-showtime-info">
          <div class="chat-showtime-time">${escapeHtml(s.time || '')}</div>
          <div class="chat-showtime-meta">
            <span>${escapeHtml(s.date || '')}</span>
            <span>•</span>
            <span>${escapeHtml(s.cinema || '')}</span>
            ${price ? `<span>•</span><span>${price}</span>` : ''}
            ${availableSeats ? `<span>•</span><span>${escapeHtml(availableSeats)}</span>` : ''}
          </div>
        </div>
      `;

        const canBook = Boolean(
          s.id && s.is_bookable &&
          (typeof s.available_seats !== 'number' || s.available_seats > 0)
        );

        if (canBook) {
          const btn = document.createElement('a');
          btn.className = 'chat-showtime-btn';
          btn.href = `/bookings/book/${encodeURIComponent(String(s.id))}/seats/`;
          btn.textContent = 'Đặt vé';
          item.appendChild(btn);
        }

        list.appendChild(item);
      });
    });

    return list;
  }

  function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
  }

  function formatMessage(text) {
    // Convert **bold** to <strong>
    let html = escapeHtml(text);
    html = html.replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>');
    // Convert newlines
    html = html.replace(/\n/g, '<br>');
    return html;
  }

  // ── Init on DOM ready ──
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', createWidget);
  } else {
    createWidget();
  }
})();
