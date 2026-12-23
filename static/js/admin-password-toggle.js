/* Django 后台密码框显示/隐藏切换。
   覆盖「添加用户」和「修改密码」页面的所有 input[type=password]。 */
(function () {
  'use strict';

  function makeToggle(input) {
    if (!input || input.dataset.pwdToggle === '1') return;
    input.dataset.pwdToggle = '1';

    var btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'admin-pwd-toggle';
    btn.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"'
      + ' style="width:18px;height:18px;fill:none;stroke:currentColor;stroke-width:1.8;'
      + 'stroke-linecap:round;stroke-linejoin:round">'
      + '<path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12Z"></path>'
      + '<circle cx="12" cy="12" r="3"></circle>'
      + '<path class="admin-pwd-toggle__slash" d="m4 4 16 16" style="display:none"></path>'
      + '</svg>';
    btn.setAttribute('aria-label', '显示密码');
    btn.setAttribute('title', '显示密码');
    btn.setAttribute('aria-pressed', 'false');
    btn.style.margin = '0 0 0 6px';
    btn.style.display = 'inline-flex';
    btn.style.alignItems = 'center';
    btn.style.justifyContent = 'center';
    btn.style.width = '32px';
    btn.style.height = '28px';
    btn.style.padding = '4px';

    btn.addEventListener('click', function () {
      var show = input.type === 'password';
      input.type = show ? 'text' : 'password';
      var slash = btn.querySelector('.admin-pwd-toggle__slash');
      if (slash) slash.style.display = show ? 'inline' : 'none';
      btn.setAttribute('aria-label', show ? '隐藏密码' : '显示密码');
      btn.setAttribute('title', show ? '隐藏密码' : '显示密码');
      btn.setAttribute('aria-pressed', show ? 'true' : 'false');
    });

    input.parentNode.appendChild(btn);
  }

  function init() {
    Array.prototype.forEach.call(
      document.querySelectorAll('input[type="password"]'),
      makeToggle
    );
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
