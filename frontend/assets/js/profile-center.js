/* 统一用户中心（Web / 分离站）：跨端资料聚合、数据入口、邮箱/手机绑定弹窗。 */
(function (global) {
  'use strict';

  var API = global.API;
  var UI = global.UI;

  var EMAIL_RE = /^[\w.+-]+@[\w-]+(\.[\w-]+)+$/;
  var PHONE_RE = /^1[3-9]\d{9}$/;
  var BIND_COOLDOWN = 30;

  function esc(value) { return UI.esc(value == null ? '' : String(value)); }

  function statCard(icon, label, value, targetHref, targetText) {
    return '<a class="pc-stat' + (targetHref ? '' : ' is-static') + '"' +
      (targetHref ? ' href="' + targetHref + '"' : '') + '>' +
      '<span class="pc-stat__icon">' + icon + '</span>' +
      '<span class="pc-stat__num">' + esc(value) + '</span>' +
      '<span class="pc-stat__label">' + esc(label) + '</span>' +
      (targetText ? '<span class="pc-stat__go">' + esc(targetText) + '</span>' : '') +
      '</a>';
  }

  function contactRow(label, value, emptyHint, actionKey, actionLabel) {
    var has = value && value.trim();
    var action = actionKey ? '<button type="button" class="pc-link" data-bind="' + actionKey + '">' +
      esc(actionLabel) + '</button>' : '';
    return '<div class="pc-contact">' +
      '<span class="pc-contact__label">' + esc(label) + '</span>' +
      '<span class="pc-contact__value' + (has ? '' : ' is-empty') + '">' +
      esc(has ? value : emptyHint) + '</span>' + action +
      '</div>';
  }

  function renderProfileCard(profile) {
    var initial = (profile.nickname || profile.username || '?').slice(0, 1);
    return '<section class="profile-card">' +
      '<div class="profile-avatar" aria-hidden="true">' + esc(initial) + '</div>' +
      '<div class="profile-info">' +
      '<h1>' + esc(profile.nickname || profile.username) + '</h1>' +
      '<p class="profile-meta"><span>@' + esc(profile.username) + '</span>' +
      '<span>加入于 ' + esc(profile.date_joined) + '</span></p>' +
      '<div class="profile-actions">' +
      '<a class="btn btn-ghost" href="' + UI.P.index + '">回到首页</a>' +
      '<a class="btn btn-ghost" href="' + UI.P.password + '">修改密码</a>' +
      '<button type="button" class="btn btn-primary" data-profile-logout>退出登录</button>' +
      '</div></div></section>' +

      '<section class="pc-card">' +
      '<header class="section-head"><div class="section-title"><span class="eyebrow">ACCOUNT</span>' +
      '<h2>账号资料</h2></div></header>' +
      contactRow('邮箱', profile.email, '未绑定邮箱', 'email', profile.email ? '更换' : '绑定') +
      contactRow('手机号', profile.phone, '未绑定手机号', 'phone', profile.phone ? '更换' : '绑定') +
      '</section>' +

      '<section class="pc-card">' +
      '<header class="section-head"><div class="section-title"><span class="eyebrow">DATA</span>' +
      '<h2>我的数据</h2></div></header>' +
      '<div class="pc-stats">' +
      statCard('✍️', '博客文章', profile.blog.articles, UI.P.index, '查看博客') +
      statCard('🖼️', '图集照片', profile.blog.photos, UI.P.gallery, '查看图集') +
      statCard('📒', '账单流水', profile.ledger.records, UI.P.bill, '去记账') +
      statCard('💰', '资金账户', profile.ledger.accounts, UI.P.bill, '去记账') +
      statCard('🗂️', '收支分类', profile.ledger.categories, UI.P.bill, '去记账') +
      statCard('🧾', '月度预算', profile.ledger.budgets, UI.P.bill, '去记账') +
      '</div></section>';
  }

  function bindLogout(scope) {
    var btn = scope.querySelector('[data-profile-logout]');
    if (!btn) return;
    btn.addEventListener('click', function () {
      API.post('/api/auth/logout/').then(function () {
        global.location.href = UI.P.login;
      }).catch(function () {
        global.location.href = UI.P.login;
      });
    });
  }

  /* ------------------------------ 绑定弹窗 ------------------------------ */

  function modalShell(title, body, footer) {
    return '<div class="pc-mask" data-pc-mask>' +
      '<div class="pc-modal" role="dialog" aria-modal="true" aria-label="' + esc(title) + '">' +
      '<header class="pc-modal__head"><h3>' + esc(title) + '</h3>' +
      '<button type="button" class="pc-modal__close" data-pc-close aria-label="关闭">×</button></header>' +
      '<div class="pc-modal__body">' + body + '</div>' +
      '<footer class="pc-modal__foot">' + footer + '</footer>' +
      '</div></div>';
  }

  function fieldLabel(text) { return '<label class="pc-label">' + esc(text) + '</label>'; }

  function openBindModal(kind, profile, refresh) {
    var existing = kind === 'email' ? profile.email : profile.phone;
    var title = kind === 'email' ? '绑定邮箱' : '绑定手机号';
    var body = '';
    var footer = '';

    if (kind === 'email') {
      body =
        fieldLabel('邮箱地址') +
        '<input id="pcEmail" class="pc-input" type="email" maxlength="191" placeholder="name@example.com" autocomplete="email">' +
        '<div class="pc-code-row">' +
        '<input id="pcEmailCode" class="pc-input" type="text" maxlength="6" inputmode="numeric" placeholder="6 位验证码">' +
        '<button type="button" id="pcSendCode" class="btn btn-ghost">获取验证码</button>' +
        '</div>' +
        '<p class="pc-status" data-pc-status hidden></p>';
      footer =
        '<button type="button" class="btn btn-ghost" data-pc-close>取消</button>' +
        '<button type="button" class="btn btn-primary" id="pcSaveEmail">保存</button>';
    } else {
      body =
        fieldLabel('手机号') +
        '<input id="pcPhone" class="pc-input" type="tel" maxlength="11" placeholder="11 位手机号">' +
        '<p class="pc-hint">手机号暂不做短信验证，后期再加验证码。</p>' +
        '<p class="pc-status" data-pc-status hidden></p>';
      footer =
        '<button type="button" class="btn btn-ghost" data-pc-close>取消</button>' +
        '<button type="button" class="btn btn-primary" id="pcSavePhone">保存</button>';
    }

    var wrap = document.createElement('div');
    wrap.innerHTML = modalShell(title, body, footer);
    var modal = wrap.firstElementChild;
    document.body.appendChild(modal);

    function close() { modal.remove(); }
    modal.addEventListener('click', function (event) {
      if (event.target === modal || event.target.hasAttribute('data-pc-close')) close();
    });

    var status = modal.querySelector('[data-pc-status]');
    function showStatus(text, isError) {
      if (!status) return;
      status.textContent = text || '';
      status.hidden = !text;
      status.classList.toggle('is-error', !!isError);
      status.classList.toggle('is-ok', !isError && !!text);
    }

    if (kind === 'email') {
      var emailInput = modal.querySelector('#pcEmail');
      var codeInput = modal.querySelector('#pcEmailCode');
      var sendBtn = modal.querySelector('#pcSendCode');
      if (existing) emailInput.value = existing;

      sendBtn.addEventListener('click', function () {
        var email = (emailInput.value || '').trim().toLowerCase();
        if (!EMAIL_RE.test(email)) { showStatus('邮箱格式不正确，请检查后重试。', true); emailInput.focus(); return; }
        sendBtn.disabled = true; sendBtn.textContent = '发送中…';
        API.post('/api/v1/me/email-code/', { email: email }).then(function (data) {
          showStatus(data.message || '验证码已发送。', false);
          codeInput.focus();
          var left = BIND_COOLDOWN;
          sendBtn.disabled = true;
          var timer = setInterval(function () {
            left -= 1;
            if (left <= 0) { clearInterval(timer); sendBtn.disabled = false; sendBtn.textContent = '重新获取'; }
            else sendBtn.textContent = left + ' 秒后重发';
          }, 1000);
        }).catch(function (error) {
          showStatus(error.message || '验证码发送失败，请稍后重试。', true);
          sendBtn.disabled = false; sendBtn.textContent = '获取验证码';
        });
      });

      modal.querySelector('#pcSaveEmail').addEventListener('click', function () {
        var email = (emailInput.value || '').trim().toLowerCase();
        var code = (codeInput.value || '').trim();
        if (!EMAIL_RE.test(email)) { showStatus('邮箱格式不正确，请检查后重试。', true); return; }
        if (!/^\d{6}$/.test(code)) { showStatus('请输入 6 位数字验证码。', true); return; }
        var saveBtn = modal.querySelector('#pcSaveEmail');
        saveBtn.disabled = true; saveBtn.textContent = '保存中…';
        API.post('/api/v1/me/email/bind/', { email: email, code: code }).then(function () {
          showStatus('邮箱已绑定。', false);
          setTimeout(function () { close(); refresh(); }, 500);
        }).catch(function (error) {
          showStatus(error.message || '绑定失败，请稍后重试。', true);
          saveBtn.disabled = false; saveBtn.textContent = '保存';
        });
      });
    } else {
      var phoneInput = modal.querySelector('#pcPhone');
      if (existing) phoneInput.value = existing;
      modal.querySelector('#pcSavePhone').addEventListener('click', function () {
        var phone = (phoneInput.value || '').trim();
        if (phone && !PHONE_RE.test(phone)) { showStatus('手机号格式不正确。', true); return; }
        var saveBtn = modal.querySelector('#pcSavePhone');
        saveBtn.disabled = true; saveBtn.textContent = '保存中…';
        API.post('/api/v1/me/phone/bind/', { phone: phone }).then(function () {
          showStatus('手机号已保存。', false);
          setTimeout(function () { close(); refresh(); }, 500);
        }).catch(function (error) {
          showStatus(error.message || '保存失败，请稍后重试。', true);
          saveBtn.disabled = false; saveBtn.textContent = '保存';
        });
      });
    }
  }

  function render(scope, site) {
    API.ensureCsrf().then(function () {
      return API.get('/api/v1/me/profile/');
    }).then(function (data) {
      var profile = data.profile;
      paint(scope, profile);
    }).catch(function (error) {
      showRoot(scope, error);
    });

    function paint(scope, profile) {
      scope.innerHTML = renderProfileCard(profile);
      bindLogout(scope);
      Array.prototype.forEach.call(scope.querySelectorAll('[data-bind]'), function (btn) {
        btn.addEventListener('click', function () {
          openBindModal(btn.getAttribute('data-bind'), profile, function () {
            API.get('/api/v1/me/profile/').then(function (fresh) {
              paint(scope, fresh.profile);
            }).catch(function (err) { showRoot(scope, err); });
          });
        });
      });
    }
  }

  function showRoot(scope, error) {
    scope.innerHTML = '<div class="page-state" role="alert">' +
      esc((error && error.message) || '加载个人中心失败。') + '</div>';
  }

  global.ProfileCenter = {
    render: render
  };
}(window));
