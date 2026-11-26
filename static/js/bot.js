/* TransportPro — виджет бота-помощника (УП).
   Общается с /api/bot, поддерживает быстрые вопросы-кнопки,
   кнопки-ссылки в ответах и диалоговый ввод для расчёта стоимости. */
(function () {
  'use strict';

  var fab = document.getElementById('botFab');
  var panel = document.getElementById('botPanel');
  if (!fab || !panel) return;

  var closeBtn = document.getElementById('botClose');
  var form = document.getElementById('botForm');
  var input = document.getElementById('botInput');
  var messages = document.getElementById('botMessages');
  var chips = document.getElementById('botChips');

  function toggle(open) {
    panel.classList.toggle('open', open);
    if (open) {
      fab.style.animation = 'none';
      setTimeout(function () { input.focus(); }, 250);
    }
  }

  fab.addEventListener('click', function () {
    toggle(!panel.classList.contains('open'));
  });
  closeBtn.addEventListener('click', function () { toggle(false); });
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') toggle(false);
  });

  function scrollDown() {
    messages.scrollTop = messages.scrollHeight;
  }

  function addMessage(node, who) {
    var div = document.createElement('div');
    div.className = 'bot-msg bot-msg-' + who;
    if (typeof node === 'string') {
      div.textContent = node;
    } else {
      div.appendChild(node);
    }
    messages.appendChild(div);
    scrollDown();
    return div;
  }

  function showTyping() {
    var div = document.createElement('div');
    div.className = 'bot-msg bot-msg-bot bot-typing';
    div.innerHTML = '<span></span><span></span><span></span>';
    messages.appendChild(div);
    scrollDown();
    return div;
  }

  function refreshChips(buttons) {
    chips.innerHTML = '';
    (buttons || []).forEach(function (label) {
      var b = document.createElement('button');
      b.type = 'button';
      b.className = 'bot-chip';
      b.dataset.q = label;
      b.textContent = label;
      chips.appendChild(b);
    });
  }

  function renderBotReply(data) {
    var text = data.text || data.reply || 'Не удалось получить ответ.';
    var wrap = document.createElement('div');
    text.split('\n').forEach(function (line, i, arr) {
      wrap.appendChild(document.createTextNode(line));
      if (i < arr.length - 1) wrap.appendChild(document.createElement('br'));
    });
    if (data.link && data.link.url) {
      var link = document.createElement('a');
      link.className = 'bot-link';
      link.href = data.link.url;
      link.textContent = data.link.label || 'Перейти';
      wrap.appendChild(document.createElement('br'));
      wrap.appendChild(link);
    }
    addMessage(wrap, 'bot');
    refreshChips(data.buttons);
  }

  function ask(question) {
    if (!question.trim()) return;
    addMessage(question, 'user');
    var typing = showTyping();

    fetch('/api/bot', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message: question })
    })
      .then(function (resp) { return resp.json(); })
      .then(function (data) {
        setTimeout(function () {
          typing.remove();
          renderBotReply(data);
        }, 450);
      })
      .catch(function () {
        typing.remove();
        addMessage('Ошибка соединения с сервером. Попробуйте ещё раз.', 'bot');
      });
  }

  form.addEventListener('submit', function (e) {
    e.preventDefault();
    var value = input.value;
    input.value = '';
    ask(value);
  });

  chips.addEventListener('click', function (e) {
    var chip = e.target.closest('.bot-chip');
    if (chip) ask(chip.dataset.q);
  });
})();
