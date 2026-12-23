/* 个人中心「修改密码」弹窗：在个人中心内弹层完成改密，复用博客改密接口。
 *
 * 原密码框不自动填写（autocomplete=off、不预填）；新密码 / 确认密码不被浏览器回填。
 * 提交走 Session Cookie + CSRF，与登录 / 注册同一套 API 封装。
 */
(function (global) {
  'use strict';

  var API = global.API;
  var UI = global.UI;

  function fieldOf(input) { return input ? input.closest('.field') : null; }

  function clearErrors(form) {
    if (!form) return;
    Array.prototype.forEach.call(form.querySelectorAll('.field-error'), function (node) {
      node.remove();
    });
    var alert = form.querySelector('.form-alert');
    if (alert) alert.remove();
    Array.prototype.forEach.call(form.querySelectorAll('.field-input'), function (node) {
      node.classList.remove('is-error', 'is-ok');
    });
  }

  function setError(input, message) {
    if (!input) return;
    var field = fieldOf(input);
    if (!field) return;
    input.classList.add('is-error');
    var node = field.querySelector('.field-error');
    if (!node) {
      node = document.createElement('p');
      node.className = 'field-error';
      field.appendChild(node);
    }
    node.textContent = message;
  }

  function clearError(input) {
    if (!input) return;
    var field = fieldOf(input);
    if (field) field.classList.remove('is-error');
    var node = field ? field.querySelector('.field-error') : null;
    if (node) node.remove();
  }

  function showAlert(form, message) {
    if (!form || !message) return;
    var alert = form.querySelector('.form-alert');
    if (!alert) {
      alert = document.createElement('div');
      alert.className = 'form-alert';
      alert.setAttribute('role', 'alert');
      form.insertBefore(alert, form.firstChild);
    }
    alert.textContent = message;
  }

  function showFieldErrors(form, errors) {
    if (!errors) return;
    Object.keys(errors).forEach(function (key) {
      var messages = errors[key] || [];
      if (key === 'non_field') { showAlert(form, messages.join(' ')); return; }
      var input = form.querySelector('#id_' + key);
      if (input) setError(input, messages[0]);
    });
  }

  function markSubmit(form, text) {
    var btn = form.querySelector('button[type=submit]');
    if (!btn) return function () {};
    var original = btn.textContent;
    btn.disabled = true;
    btn.textContent = text || '提交中…';
    return function () { btn.disabled = false; btn.textContent = original; };
  }

  function flash(container, message, isError) {
    if (!container || !message) return;
    var old = container.querySelector('.mall-flash');
    if (old) old.remove();
    var node = document.createElement('p');
    node.className = 'mall-flash' + (isError ? ' is-error' : ' is-ok');
    node.setAttribute('role', 'alert');
    node.textContent = message;
    container.insertBefore(node, container.firstChild);
    if (!isError) {
      setTimeout(function () { if (node.parentNode) node.parentNode.removeChild(node); }, 2600);
    }
  }

  function bindLive(input, validator) {
    if (!input) return;
    input.addEventListener('blur', function () {
      var message = validator((input.value || '').trim());
      if (message) setError(input, message); else clearError(input);
    });
    input.addEventListener('input', function () { clearError(input); });
  }

  function bindStrength(input, box) {
    if (!input || !box) return;
    var text = box.querySelector('[data-strength-text]');
    var labels = ['密码强度', '偏弱', '一般', '不错', '很强'];
    input.addEventListener('input', function () {
      var value = input.value || '';
      box.hidden = !value;
      var level = 0;
      if (value.length >= 8) level += 1;
      if (value.length >= 12) level += 1;
      if (/[A-Za-z]/.test(value) && /\d/.test(value)) level += 1;
      if (/[^A-Za-z0-9]/.test(value) || /[A-Z]/.test(value)) level += 1;
      level = Math.min(level, 4);
      box.setAttribute('data-level', String(level));
      if (text) text.textContent = labels[level];
    });
  }

  // ---------------------------------------------------------- 校验规则

  function oldMessage(value) {
    return value ? '' : '请输入当前密码。';
  }

  function passwordMessage(value) {
    if (!value) return '请输入新密码。';
    if (value.length < 8) return '密码至少 8 位。';
    if (value.length > 32) return '密码最多 32 位。';
    if (!/[A-Za-z]/.test(value) || !/\d/.test(value)) return '密码需同时包含字母和数字。';
    return '';
  }

  function confirmMessage(value, first) {
    if (!value) return '请再次输入新密码。';
    if (first && value !== first) return '两次输入的新密码不一致。';
    return '';
  }

  // ---------------------------------------------------------- 弹窗模板

  function passwordModal() {
    return '' +
      '<div class="modal" id="pwdModal" hidden>' +
        '<div class="modal-backdrop" data-pwd-close></div>' +
        '<div class="modal-card" role="dialog" aria-modal="true" aria-labelledby="pwdModalTitle">' +
          '<button type="button" class="modal-close" data-pwd-close aria-label="关闭">&times;</button>' +
          '<h3 class="modal-title" id="pwdModalTitle">修改密码</h3>' +
          '<form class="pwd-form" id="pwdForm" novalidate>' +
            '<div class="field"><label for="id_old_password">当前密码</label>' +
              '<input class="field-input" type="password" id="id_old_password" name="old_password" ' +
              'autocomplete="off" placeholder="请输入当前登录密码" maxlength="32"></div>' +
            '<div class="field"><label for="id_password1">新密码</label>' +
              '<input class="field-input" type="password" id="id_password1" name="password1" ' +
              'autocomplete="new-password" placeholder="至少 8 位，含字母和数字" maxlength="32">' +
              '<div class="strength" data-strength hidden>' +
                '<div class="strength-bars" aria-hidden="true"><i></i><i></i><i></i><i></i></div>' +
                '<span class="strength-text" data-strength-text>密码强度</span>' +
              '</div></div>' +
            '<div class="field"><label for="id_password2">确认新密码</label>' +
              '<input class="field-input" type="password" id="id_password2" name="password2" ' +
              'autocomplete="new-password" placeholder="再次输入新密码" maxlength="32"></div>' +
            '<div class="info-actions"><button class="btn btn-primary" type="submit">保存新密码</button></div>' +
          '</form>' +
        '</div>' +
      '</div>';
  }

  // ---------------------------------------------------------- 挂载

  function render(container) {
    if (!container) return;

    container.innerHTML = passwordModal();

    var modal = document.getElementById('pwdModal');
    var form = document.getElementById('pwdForm');
    var oldInput = document.getElementById('id_old_password');
    var pwd1 = document.getElementById('id_password1');
    var pwd2 = document.getElementById('id_password2');

    function openModal() {
      clearErrors(form);
      form.reset();
      var box = form.querySelector('[data-strength]');
      if (box) box.hidden = true;
      var oldFlash = container.querySelector('.mall-flash');
      if (oldFlash) oldFlash.remove();
      modal.hidden = false;
      oldInput.focus();
    }

    function closeModal() {
      modal.hidden = true;
      form.reset();
      clearErrors(form);
      var box = form.querySelector('[data-strength]');
      if (box) box.hidden = true;
    }

    // 打开入口：个人中心「修改密码」按钮
    var openBtn = document.querySelector('[data-pwd-open]');
    if (openBtn) openBtn.addEventListener('click', openModal);

    Array.prototype.forEach.call(container.querySelectorAll('[data-pwd-close]'), function (el) {
      el.addEventListener('click', closeModal);
    });

    document.addEventListener('keydown', function (event) {
      if (event.key === 'Escape' && !modal.hidden) closeModal();
    });

    bindLive(oldInput, oldMessage);
    bindLive(pwd1, passwordMessage);
    bindLive(pwd2, function (value) { return confirmMessage(value, pwd1.value); });
    bindStrength(pwd1, form.querySelector('[data-strength]'));

    form.addEventListener('submit', function (event) {
      event.preventDefault();
      clearErrors(form);

      var oldVal = oldInput.value.trim();
      var p1 = pwd1.value;
      var p2 = pwd2.value;

      var firstError =
        oldMessage(oldVal) || passwordMessage(p1) || confirmMessage(p2, p1);
      if (firstError) {
        if (oldMessage(oldVal)) setError(oldInput, oldMessage(oldVal));
        if (passwordMessage(p1)) setError(pwd1, passwordMessage(p1));
        if (confirmMessage(p2, p1)) setError(pwd2, confirmMessage(p2, p1));
        return;
      }

      var payload = { old_password: oldVal, password1: p1, password2: p2 };
      var release = markSubmit(form, '正在保存…');

      API.ensureCsrf().then(function () {
        return API.post('/api/auth/password-change/', payload);
      }).then(function (data) {
        release();
        closeModal();
        flash(container, (data && data.message) || '密码已修改。');
      }).catch(function (error) {
        release();
        showFieldErrors(form, error.errors);
        if (!error.errors) showAlert(form, error.message || '修改失败，请稍后再试。');
      });
    });
  }

  global.ProfilePassword = { render: render };
}(window));
