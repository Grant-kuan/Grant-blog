/* 全站共享留言弹窗：博客服务端模板、商城 SPA、个人中心统一接入。
 * 依赖 api.js 提供的 global.API（cookie 认证 + CSRF + 统一错误信封）。
 * 接口复用商城留言：GET  /mall/api/contact/          历史留言
 *                  POST /mall/api/contact/submit/    提交留言
 * 暴露 global.openContactModal()，并对所有 [data-contact-open] 按钮做委托绑定。
 */
(function (global) {
  'use strict';

  var API = global.API;
  var overlayEl = null;
  var escHandler = null;

  function esc(value) {
    return String(value == null ? '' : value).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }

  function closeModal() {
    if (overlayEl) { overlayEl.remove(); overlayEl = null; }
    if (escHandler) { document.removeEventListener('keydown', escHandler); escHandler = null; }
  }

  function threadItem(t) {
    var replies = (t.replies || []).map(function (r) {
      return '<li class="contact-reply"><strong>官方回复 · ' + esc(r.received_at || '') + '</strong><p>' + esc(r.body) + '</p></li>';
    }).join('');
    var replyBlock = t.reply_body
      ? '<div class="contact-reply contact-reply--latest"><strong>官方回复 · ' + esc(t.replied_at || '') + '</strong><p>' + esc(t.reply_body) + '</p></div>' : '';
    return '' +
      '<article class="contact-thread">' +
        '<header><span class="contact-subject">' + esc(t.subject) + '</span><span class="contact-time">' + esc(t.received_at || '') + '</span></header>' +
        '<p class="contact-body">' + esc(t.body) + '</p>' + replyBlock +
        (replies ? '<ul class="contact-replies">' + replies + '</ul>' : '') +
      '</article>';
  }

  function loadThreads(threadsBox) {
    API.get('/mall/api/contact/').then(function (data) {
      var threads = data.threads || [];
      threadsBox.innerHTML = threads.length
        ? '<div class="contact-thread-list">' + threads.map(threadItem).join('') + '</div>'
        : '<p class="contact-empty">还没有留言，欢迎留下你的问题或建议。</p>';
    }).catch(function () { threadsBox.innerHTML = ''; });
  }

  function clearErrors(form) {
    form.querySelectorAll('.field-error, .form-alert').forEach(function (n) { n.remove(); });
  }

  function showFieldErrors(form, errors) {
    if (!errors) return;
    Object.keys(errors).forEach(function (key) {
      var input = form.querySelector('[name="' + key + '"]');
      if (!input) return;
      var field = input.closest('.field');
      if (!field) return;
      var msg = (errors[key] && errors[key][0]) || '';
      var el = document.createElement('p');
      el.className = 'field-error';
      el.textContent = msg;
      field.appendChild(el);
    });
  }

  function showAlert(form, message) {
    if (!message) return;
    var alert = document.createElement('p');
    alert.className = 'form-alert';
    alert.textContent = message;
    form.insertBefore(alert, form.firstChild);
  }

  function openModal() {
    if (!API) return;
    closeModal();

    var overlay = document.createElement('div');
    overlay.className = 'modal contact-modal';
    overlay.id = 'contactModal';
    overlay.innerHTML =
      '<div class="modal-backdrop" data-contact-close></div>' +
      '<div class="modal-card contact-modal__card" role="dialog" aria-modal="true" aria-labelledby="contactTitle">' +
        '<button type="button" class="modal-close" data-contact-close aria-label="关闭">&times;</button>' +
        '<h3 class="modal-title" id="contactTitle">联系我们</h3>' +
        '<div class="contact-threads contact-threads--modal" id="contactThreads"></div>' +
        '<form class="auth-form" id="contactForm">' +
          '<div class="field"><label for="id_sender_name">称呼</label>' +
            '<input class="field-input" id="id_sender_name" name="sender_name" autocomplete="name"></div>' +
          '<div class="field"><label for="id_sender_email">联系邮箱</label>' +
            '<input class="field-input" id="id_sender_email" name="sender_email" type="email" autocomplete="email" placeholder="用于接收回复" inputmode="email"></div>' +
          '<div class="field"><label for="id_subject">主题</label>' +
            '<input class="field-input" id="id_subject" name="subject" maxlength="200"></div>' +
          '<div class="field"><label for="id_body">留言内容</label>' +
            '<textarea class="field-input" id="id_body" rows="5" placeholder="请描述您的问题或建议"></textarea></div>' +
          '<button class="btn btn-primary btn-block" type="submit">提交留言</button>' +
        '</form>' +
        '<p class="contact-footer">客服邮箱：<a href="mailto:jkuanh@163.com">jkuanh@163.com</a></p>' +
      '</div>';
    document.body.appendChild(overlay);
    overlayEl = overlay;

    loadThreads(overlay.querySelector('#contactThreads'));

    Array.prototype.forEach.call(overlay.querySelectorAll('[data-contact-close]'), function (el) {
      el.addEventListener('click', closeModal);
    });
    escHandler = function (event) { if (event.key === 'Escape') closeModal(); };
    document.addEventListener('keydown', escHandler);

    var form = overlay.querySelector('#contactForm');
    form.addEventListener('submit', function (event) {
      event.preventDefault();
      clearErrors(form);
      var payload = {
        sender_name: form.querySelector('#id_sender_name').value.trim(),
        sender_email: form.querySelector('#id_sender_email').value.trim(),
        subject: form.querySelector('#id_subject').value.trim(),
        body: form.querySelector('#id_body').value.trim()
      };
      var submitBtn = form.querySelector('button[type="submit"]');
      var originalText = submitBtn ? submitBtn.textContent : '';
      if (submitBtn) { submitBtn.disabled = true; submitBtn.textContent = '提交中…'; }

      API.post('/mall/api/contact/submit/', payload).then(function (res) {
        if (submitBtn) { submitBtn.disabled = false; submitBtn.textContent = originalText; }
        form.reset();
        loadThreads(overlay.querySelector('#contactThreads'));
        showAlert(form, res.message || '留言已提交。');
      }).catch(function (err) {
        if (submitBtn) { submitBtn.disabled = false; submitBtn.textContent = originalText; }
        showFieldErrors(form, err.errors);
        showAlert(form, err.message || '提交失败，请稍后重试。');
      });
    });
  }

  // 委托绑定：动态插入的导航按钮同样生效
  document.addEventListener('click', function (event) {
    var btn = event.target.closest('[data-contact-open]');
    if (btn) openModal();
  });

  global.openContactModal = openModal;
})(window);
