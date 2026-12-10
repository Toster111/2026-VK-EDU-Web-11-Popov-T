(function () {
  const meta = document.querySelector('meta[name="csrf-token"]');
  const csrf = meta ? meta.content : '';
  const cfg = document.body.dataset;

  async function post(url, data) {
    const response = await fetch(url, {
      method: 'POST',
      headers: {'X-CSRFToken': csrf, 'X-Requested-With': 'XMLHttpRequest'},
      body: new URLSearchParams(data),
      credentials: 'same-origin',
    });
    let json = null;
    try { json = await response.json(); } catch (e) { /* ответ не JSON */ }
    return {status: response.status, ok: response.ok, data: json};
  }

  function handleError(res) {
    if (res.status === 401) {
      window.location.href = cfg.loginUrl + '?next=' +
        encodeURIComponent(location.pathname + location.search);
      return;
    }
    const defaults = {
      400: 'Некорректный запрос.',
      403: 'Доступ запрещён (возможно, устарела сессия — обновите страницу).',
      404: 'Объект не найден.',
      405: 'Неверный метод запроса.',
      409: 'Вы уже голосовали.',
    };
    alert((res.data && res.data.error) || defaults[res.status] || 'Ошибка запроса (' + res.status + ')');
  }

  function voteButtons(box) {
    return box.querySelectorAll('button[data-vote]');
  }

  function lockVotes(box, clicked) {
    voteButtons(box).forEach(function (b) {
      b.disabled = true;
      b.title = 'Вы уже проголосовали';
    });
    if (clicked) clicked.classList.add('active');
  }

  document.addEventListener('click', async function (e) {
    const btn = e.target.closest('button[data-vote]');
    if (!btn || btn.disabled) return;
    const box = btn.closest('[data-vote-box]');
    if (!box) return;
    const url = box.dataset.kind === 'question' ? cfg.voteQuestionUrl : cfg.voteAnswerUrl;

    voteButtons(box).forEach(function (b) { b.disabled = true; });
    try {
      const res = await post(url, {id: box.dataset.id, type: btn.dataset.vote});
      if (res.ok) {
        box.querySelector('.score').textContent = res.data.rating;
        lockVotes(box, btn);
      } else {
        handleError(res);
        if (res.status === 409) {
          lockVotes(box, null);
        } else {
          voteButtons(box).forEach(function (b) { b.disabled = false; });
        }
      }
    } catch (err) {
      alert('Не удалось связаться с сервером.');
      voteButtons(box).forEach(function (b) { b.disabled = false; });
    }
  });

  document.addEventListener('change', async function (e) {
    const checkbox = e.target.closest('.correct-checkbox');
    if (!checkbox) return;
    const wanted = checkbox.checked;
    try {
      const res = await post(cfg.correctUrl, {
        question_id: checkbox.dataset.questionId,
        answer_id: checkbox.dataset.answerId,
      });
      if (res.ok) {
        document.querySelectorAll('.correct-checkbox').forEach(function (c) {
          c.checked = (c === checkbox) && res.data.is_correct;
        });
        document.querySelectorAll('.offer').forEach(function (el) { el.classList.remove('correct'); });
        if (res.data.is_correct) checkbox.closest('.offer').classList.add('correct');
      } else {
        checkbox.checked = !wanted;
        handleError(res);
      }
    } catch (err) {
      checkbox.checked = !wanted;
      alert('Не удалось связаться с сервером.');
    }
  });
})();
