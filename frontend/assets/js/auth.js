/* 登录 / 注册 / 重置密码：全部通过 JSON 接口提交。 */
(function (global) {
  'use strict';

  var API = global.API;

  function page(name) {
    return (global.UI && global.UI.P && global.UI.P[name]) || ('/app/' + name + '.html');
  }

  // 注册回跳来源：记账本 Web 注册成功后返回登录页；App 注册仍回传会话并自动续登。
  function registerSource() {
    var from = '';
    try { from = new URLSearchParams(global.location.search).get('from') || ''; } catch (e) { from = ''; }
    return ['ledger', 'app'].indexOf(from) >= 0 ? from : '';
  }

  // 账单端会话仅保存在当前标签页。
  function persistLedgerSession(user, token) {
    if (!user || !user.id || !token) throw new Error('注册响应缺少有效会话信息。');
    global.sessionStorage.setItem('grant_session_v2', JSON.stringify(user));
    global.sessionStorage.setItem('grant_token_v2:' + user.id, token);
  }

  function ledgerReturnUrl(user, token) {
    var params = [
      'backendToken=' + encodeURIComponent(token || ''),
      'backendUserId=' + encodeURIComponent(user.id || ''),
      'backendUsername=' + encodeURIComponent(user.username || ''),
      'backendPhone=' + encodeURIComponent(user.phone || '')
    ];
    var query = params.join('&');
    // App 端无浏览器会话，注册成功后回开账单 H5（带后端会话参数），由其拉起进入。
    return '/bill/#/pages/auth/auth?' + query;
  }

  function afterRegisterSuccess(data) {
    var source = registerSource();
    if (source === 'ledger') {
      global.location.href = '/bill/#/pages/auth/auth';
      return;
    }
    if (source === 'app' && data && data.user && data.token) {
      persistLedgerSession(data.user, data.token);
      global.location.href = ledgerReturnUrl(data.user, data.token);
      return;
    }
    global.location.href = page('login');
  }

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
    input.classList.remove('is-error');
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

  function bindLive(input, validator) {
    if (!input) return;
    input.addEventListener('blur', function () {
      var message = validator((input.value || '').trim());
      if (message) setError(input, message); else clearError(input);
    });
    input.addEventListener('input', function () { clearError(input); });
  }

  function emailMessage(value) {
    if (!value) return '';
    if (/[^\x00-\x7F]/.test(value)) return '邮箱不能包含中文或全角字符，请使用英文地址。';
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(value)) return '邮箱格式不正确，例如 name@example.com。';
    return '';
  }

  function passwordMessage(value) {
    if (!value) return '请输入密码。';
    if (value.length < 8) return '密码至少 8 位。';
    if (value.length > 32) return '密码最多 32 位。';
    if (!/[A-Za-z]/.test(value) || !/\d/.test(value)) return '密码需同时包含字母和数字。';
    return '';
  }

  function togglePassword() {
    Array.prototype.forEach.call(document.querySelectorAll('[data-toggle-password]'), function (btn) {
      btn.addEventListener('click', function () {
        var input = document.getElementById(btn.getAttribute('data-target'));
        if (!input) return;
        var show = input.type === 'password';
        input.type = show ? 'text' : 'password';
        btn.setAttribute('aria-label', show ? '隐藏密码' : '显示密码');
        btn.setAttribute('title', show ? '隐藏密码' : '显示密码');
        btn.setAttribute('aria-pressed', show ? 'true' : 'false');
        btn.classList.toggle('is-visible', show);
      });
    });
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

  function bindCaptcha(kind) {
    var img = document.getElementById('captchaImg');
    var input = document.getElementById('id_captcha');
    if (!img) return;
    var form = img.closest('form');

    function refresh() {
      if (input) {
        input.value = '';
        clearError(input);
      }
      if (kind === 'login') {
        API.get('/api/v1/auth/captcha/').then(function (data) {
          if (!data.challengeId || !data.imageUrl) throw new Error('验证码响应无效。');
          form.dataset.challengeId = data.challengeId;
          img.src = API.base + '/api/v1' + data.imageUrl;
        }).catch(function (error) {
          showAlert(form, error.message || '验证码加载失败，请点击图片重试。');
        });
        return;
      }
      img.src = API.captchaUrl(kind, { refresh: true });
    }
    if (kind === 'login' || !img.getAttribute('src')) refresh();

    Array.prototype.forEach.call(document.querySelectorAll('[data-captcha-refresh]'), function (btn) {
      btn.addEventListener('click', refresh);
    });

    if (input) {
      input.addEventListener('input', function () {
        var value = input.value;
        if (kind === 'login') {
          var digits = value.replace(/\D/g, '').slice(0, 6);
          if (digits !== value) input.value = digits;
        } else {
          var code = value.replace(/[^A-Za-z0-9]/g, '').slice(0, 6).toUpperCase();
          if (code !== value) input.value = code;
        }
        clearError(input);
      });
    }
  }

  function setStatus(node, text, isError) {
    if (!node) return;
    node.textContent = text || '';
    node.hidden = !text;
    node.classList.toggle('is-error', !!isError);
    node.classList.toggle('is-ok', !isError && !!text);
  }

  function startCooldown(btn, seconds, label) {
    if (!btn) return;
    var left = Math.max(parseInt(seconds, 10) || 0, 0);
    if (btn.dataset.timer) {
      clearInterval(parseInt(btn.dataset.timer, 10));
      delete btn.dataset.timer;
    }
    if (!left) {
      btn.disabled = false;
      btn.textContent = label;
      return;
    }
    btn.disabled = true;
    btn.textContent = left + ' 秒后重发';
    var timer = setInterval(function () {
      left -= 1;
      if (left <= 0) {
        clearInterval(timer);
        delete btn.dataset.timer;
        btn.disabled = false;
        btn.textContent = label;
      } else {
        btn.textContent = left + ' 秒后重发';
      }
    }, 1000);
    btn.dataset.timer = String(timer);
  }

  function bindEmailCode(form) {
    var btn = form.querySelector('#sendEmailCode');
    var emailInput = form.querySelector('#id_email');
    var status = form.querySelector('#emailCodeStatus');
    if (!btn || !emailInput) return;
    var label = btn.getAttribute('data-label') || '获取验证码';
    var url = btn.getAttribute('data-url');
    var cooldown = btn.getAttribute('data-cooldown') || '30';

    btn.addEventListener('click', function () {
      if (btn.disabled) return;
      var email = (emailInput.value || '').trim();
      var message = emailMessage(email);
      if (message) {
        setError(emailInput, message);
        emailInput.focus();
        return;
      }

      btn.disabled = true;
      btn.textContent = '发送中…';
      API.post(url, { email: email }).then(function (data) {
        setStatus(status, data.message, false);
        startCooldown(btn, data.cooldown || cooldown, label);
        var codeInput = form.querySelector('#id_email_code');
        if (codeInput) codeInput.focus();
      }).catch(function (error) {
        setStatus(status, error.message || '发送失败，请稍后重试。', true);
        startCooldown(btn, (error.data && error.data.cooldown) || 0, label);
      });
    });
  }

  function showFieldErrors(form, errors) {
    if (!errors) return;
    Object.keys(errors).forEach(function (key) {
      var messages = errors[key] || [];
      if (key === 'non_field') {
        showAlert(form, messages.join(' '));
        return;
      }
      var input = form.querySelector('#id_' + key);
      if (input) {
        setError(input, messages[0]);
        if (!form.querySelector('.form-alert')) showAlert(form, '请按提示修改后再提交。');
      }
    });
  }

  function markSubmit(form, text) {
    var btn = form.querySelector('button[type=submit]');
    if (!btn) return function () {};
    var original = btn.textContent;
    btn.disabled = true;
    btn.textContent = text || '提交中…';
    return function () {
      btn.disabled = false;
      btn.textContent = original;
    };
  }

  function submitAuth(form, url, redirectFallback) {
    form.addEventListener('submit', function (event) {
      event.preventDefault();
      clearErrors(form);
      var payload = {};
      Array.prototype.forEach.call(form.querySelectorAll('input, select, textarea'), function (input) {
        if (!input.name) return;
        if (input.type === 'checkbox') payload[input.name] = input.checked ? 'on' : '';
        else payload[input.name] = input.value;
      });
      if (document.body.dataset.page === 'login') {
        payload.challengeId = form.dataset.challengeId || '';
      }

      var release = markSubmit(form, form.getAttribute('data-submit-text'));
      API.ensureCsrf().then(function () {
        return API.post(url, payload);
      }).then(function (data) {
        // 注册页：按来源跨端建会话后回跳；其余登录/重置沿用 redirect。
        if (document.body.dataset.page === 'register') {
          afterRegisterSuccess(data);
          return;
        }
        if (document.body.dataset.page === 'login') {
          API.setTabSession(data.token, data.user);
        }
        var target = data.redirect || redirectFallback;
        if (target) {
          global.location.href = target;
        } else {
          release();
        }
      }).catch(function (error) {
        release();
        showFieldErrors(form, error.errors);
        if (!error.errors) showAlert(form, error.message || '提交失败，请稍后再试。');
        var refreshBtn = form.querySelector('[data-captcha-refresh]');
        if (refreshBtn && form.querySelector('#id_captcha')) refreshBtn.click();
      });
    });
  }

  function bindLogin() {
    var form = document.getElementById('loginForm');
    if (!form) return;
    togglePassword();
    bindCaptcha('login');
    bindLive(form.querySelector('#id_username'), function (value) {
      return value ? '' : '请输入用户名或邮箱。';
    });
    bindLive(form.querySelector('#id_password'), function (value) {
      return value ? '' : '请输入密码。';
    });
    bindLive(form.querySelector('#id_captcha'), function (value) {
      if (!value) return '请输入数字验证码。';
      if (!/^\d{6}$/.test(value)) return '验证码为 6 位数字。';
      return '';
    });
    submitAuth(form, '/api/v1/auth/login/', page('index'));
  }

  function bindRegister() {
    var form = document.getElementById('registerForm');
    if (!form) return;
    togglePassword();
    bindCaptcha('register');
    bindStrength(form.querySelector('#id_password1'), form.querySelector('[data-strength]'));
    // 统一注册入口：提交到账单后端接口，注册成功后回到博客登录页。
    var registerUrl = '/api/v1/auth/register/';

    bindLive(form.querySelector('#id_username'), function (value) {
      if (!value) return '请输入用户名。';
      if (value.length < 3 || value.length > 20) return '用户名需 3–20 位。';
      return '';
    });
    bindLive(form.querySelector('#id_captcha'), function (value) {
      if (!value) return '请输入字母+数字验证码。';
      if (!/^[A-Za-z0-9]{6}$/.test(value)) return '验证码为 6 位字母或数字。';
      return '';
    });
    bindLive(form.querySelector('#id_password1'), passwordMessage);
    bindLive(form.querySelector('#id_password2'), function (value) {
      if (!value) return '请再次输入密码。';
      var first = form.querySelector('#id_password1');
      if (first && value !== first.value) return '两次输入的密码不一致。';
      return '';
    });

    var agree = form.querySelector('#id_agree');
    if (agree) {
      agree.addEventListener('change', function () {
        if (agree.checked) clearError(agree);
      });
    }

    form.addEventListener('submit', function (event) {
      if (agree && !agree.checked) {
        event.preventDefault();
        event.stopImmediatePropagation();
        setError(agree, '请先勾选同意条款。');
        return;
      }
    });
    submitAuth(form, registerUrl, page('index'));
  }

  function bindReset() {
    var form = document.getElementById('resetForm');
    if (!form) return;
    togglePassword();
    bindCaptcha('reset');
    bindEmailCode(form);
    bindStrength(form.querySelector('#id_password1'), form.querySelector('[data-strength]'));

    bindLive(form.querySelector('#id_email'), emailMessage);
    bindLive(form.querySelector('#id_email_code'), function (value) {
      if (!value) return '请输入邮箱验证码。';
      if (!/^\d{6}$/.test(value)) return '邮箱验证码为 6 位数字。';
      return '';
    });
    bindLive(form.querySelector('#id_password1'), passwordMessage);
    bindLive(form.querySelector('#id_password2'), function (value) {
      if (!value) return '请再次输入新密码。';
      var first = form.querySelector('#id_password1');
      if (first && value !== first.value) return '两次输入的新密码不一致。';
      return '';
    });
    bindLive(form.querySelector('#id_captcha'), function (value) {
      if (!value) return '请输入字母+数字验证码。';
      if (!/^[A-Za-z0-9]{6}$/.test(value)) return '验证码为 6 位字母或数字。';
      return '';
    });
    submitAuth(form, '/api/auth/password-reset/', page('login'));
  }

  function bindPasswordChange() {
    var form = document.getElementById('passwordChangeForm');
    if (!form) return;
    togglePassword();
    bindStrength(form.querySelector('#id_password1'), form.querySelector('[data-strength]'));

    bindLive(form.querySelector('#id_old_password'), function (value) {
      return value ? '' : '请输入当前密码。';
    });
    bindLive(form.querySelector('#id_password1'), passwordMessage);
    bindLive(form.querySelector('#id_password2'), function (value) {
      if (!value) return '请再次输入新密码。';
      var first = form.querySelector('#id_password1');
      if (first && value !== first.value) return '两次输入的新密码不一致。';
      return '';
    });

    form.addEventListener('submit', function (event) {
      event.preventDefault();
      clearErrors(form);
      var payload = {
        old_password: form.querySelector('#id_old_password').value,
        password1: form.querySelector('#id_password1').value,
        password2: form.querySelector('#id_password2').value
      };
      var release = markSubmit(form, '正在保存…');
      API.ensureCsrf().then(function () {
        return API.post('/api/auth/password-change/', payload);
      }).then(function (data) {
        release();
        showAlert(form, data.message || '密码已修改。');
        form.reset();
      }).catch(function (error) {
        release();
        showFieldErrors(form, error.errors);
        if (!error.errors) showAlert(form, error.message || '修改失败，请稍后再试。');
      });
    });
  }

  global.AuthUI = {
    bindLogin: bindLogin,
    bindRegister: bindRegister,
    bindReset: bindReset,
    bindPasswordChange: bindPasswordChange
  };
}(window));
