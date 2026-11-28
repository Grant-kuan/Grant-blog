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
    btn.textContent = '显示';
    btn.setAttribute('aria-label', '显示或隐藏密码');
    btn.style.margin = '0 0 0 6px';
    btn.style.padding = '4px 10px';

    btn.addEventListener('click', function () {
      var show = input.type === 'password';
      input.type = show ? 'text' : 'password';
      btn.textContent = show ? '隐藏' : '显示';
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
