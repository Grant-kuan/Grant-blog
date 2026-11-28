/* ===========================================================
   匡·博客 — 前端交互
   1) 顶栏滚动状态 / 移动端菜单
   2) 回到顶部
   3) 图库灯箱
   4) 复制文章链接
   5) 订阅表单（前端演示）
   6) 登录 / 注册表单校验 + 密码显隐 + 强度
   =========================================================== */
(function () {
  'use strict';

  /* ---------- 通用小工具 ---------- */
  function $(selector, scope) {
    return (scope || document).querySelector(selector);
  }

  function $all(selector, scope) {
    return Array.prototype.slice.call((scope || document).querySelectorAll(selector));
  }

  function showToast(message) {
    var toast = $('#copyToast');
    if (!toast) {
      toast = document.createElement('div');
      toast.id = 'copyToast';
      toast.className = 'copy-toast';
      toast.setAttribute('role', 'status');
      document.body.appendChild(toast);
    }
    toast.textContent = message;
    toast.hidden = false;
    clearTimeout(showToast._timer);
    showToast._timer = setTimeout(function () {
      toast.hidden = true;
    }, 2200);
  }

  /* ---------- 首页轮播 ---------- */
  function initCarousel(scope) {
    var carousel = (scope || document).querySelector('[data-carousel]');
    if (!carousel) return;
    var track = carousel.querySelector('.carousel-track');
    var slides = $all('.carousel-slide', carousel);
    var dots = $all('[data-carousel-index]', carousel);
    var prev = carousel.querySelector('[data-carousel-prev]');
    var next = carousel.querySelector('[data-carousel-next]');
    if (!track || slides.length <= 1) return;

    var index = 0;
    var timer = null;
    var reduceMotion = window.matchMedia &&
      window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    var interval = Number(carousel.dataset.interval) || 5000;

    function show(i) {
      index = (i + slides.length) % slides.length;
      track.style.transform = 'translateX(-' + index * 100 + '%)';
      dots.forEach(function (dot, di) {
        dot.classList.toggle('is-active', di === index);
        dot.setAttribute('aria-current', di === index ? 'true' : 'false');
      });
    }

    function stop() {
      if (timer) {
        clearInterval(timer);
        timer = null;
      }
    }

    function start() {
      stop();
      if (!reduceMotion) timer = setInterval(function () { show(index + 1); }, interval);
    }

    if (prev) prev.addEventListener('click', function () { show(index - 1); start(); });
    if (next) next.addEventListener('click', function () { show(index + 1); start(); });
    dots.forEach(function (dot) {
      dot.addEventListener('click', function () {
        show(Number(dot.getAttribute('data-carousel-index')));
        start();
      });
    });

    carousel.addEventListener('mouseenter', stop);
    carousel.addEventListener('mouseleave', start);
    carousel.addEventListener('focusin', stop);
    carousel.addEventListener('focusout', start);

    var touchStartX = null;
    carousel.addEventListener('touchstart', function (event) {
      touchStartX = event.touches[0].clientX;
      stop();
    }, { passive: true });
    carousel.addEventListener('touchend', function (event) {
      if (touchStartX === null) return;
      var dx = event.changedTouches[0].clientX - touchStartX;
      if (Math.abs(dx) > 40) show(index + (dx < 0 ? 1 : -1));
      touchStartX = null;
      start();
    }, { passive: true });

    show(0);
    start();
  }

  /* ---------- 1. 顶栏与移动端菜单 ---------- */
  var header = $('#siteHeader');
  if (header) {
    var onScroll = function () {
      header.classList.toggle('is-scrolled', window.scrollY > 12);
    };
    onScroll();
    window.addEventListener('scroll', onScroll, { passive: true });
  }

  var navToggle = $('#navToggle');
  var navPanel = $('#navPanel');

  if (navToggle && navPanel) {
    var closeNav = function () {
      navPanel.classList.remove('is-open');
      navToggle.setAttribute('aria-expanded', 'false');
    };

    navToggle.addEventListener('click', function () {
      var open = navPanel.classList.toggle('is-open');
      navToggle.setAttribute('aria-expanded', open ? 'true' : 'false');
    });

    $all('a', navPanel).forEach(function (link) {
      link.addEventListener('click', closeNav);
    });

    document.addEventListener('click', function (event) {
      if (!navPanel.contains(event.target) && !navToggle.contains(event.target)) {
        closeNav();
      }
    });

    document.addEventListener('keydown', function (event) {
      if (event.key === 'Escape') {
        closeNav();
      }
    });

    window.addEventListener('resize', function () {
      if (window.innerWidth > 860) closeNav();
    });
  }

  /* ---------- 2. 回到顶部 ---------- */
  initCarousel();
  var backTop = $('#backTop');
  if (backTop) {
    var toggleBackTop = function () {
      backTop.classList.toggle('is-visible', window.scrollY > 460);
    };
    toggleBackTop();
    window.addEventListener('scroll', toggleBackTop, { passive: true });
    backTop.addEventListener('click', function () {
      window.scrollTo({ top: 0, behavior: 'smooth' });
    });
  }

  /* ---------- 3. 图库灯箱 ---------- */
  var lightbox = $('#lightbox');
  var lightboxImg = $('#lightboxImg');
  var lightboxCaption = $('#lightboxCaption');

  if (lightbox && lightboxImg) {
    var lastTrigger = null;

    var openLightbox = function (figure) {
      var img = $('img', figure);
      var caption = $('figcaption strong', figure);
      lastTrigger = figure;
      lightboxImg.src = figure.getAttribute('data-src') || (img && img.src) || '';
      lightboxImg.alt = img ? img.alt : '';
      lightboxCaption.textContent = figure.getAttribute('data-caption') ||
        (caption ? caption.textContent : '');
      lightbox.hidden = false;
      document.body.style.overflow = 'hidden';
      var closeBtn = $('.lightbox-close', lightbox);
      if (closeBtn) closeBtn.focus();
    };

    var closeLightbox = function () {
      lightbox.hidden = true;
      lightboxImg.src = '';
      document.body.style.overflow = '';
      if (lastTrigger) lastTrigger.focus();
      lastTrigger = null;
    };

    $all('.photo').forEach(function (figure) {
      figure.setAttribute('tabindex', '0');
      figure.setAttribute('role', 'button');
      figure.addEventListener('click', function () {
        openLightbox(figure);
      });
      figure.addEventListener('keydown', function (event) {
        if (event.key === 'Enter' || event.key === ' ') {
          event.preventDefault();
          openLightbox(figure);
        }
      });
    });

    lightbox.addEventListener('click', function (event) {
      if (event.target === lightbox || event.target.classList.contains('lightbox-close')) {
        closeLightbox();
      }
    });

    document.addEventListener('keydown', function (event) {
      if (event.key === 'Escape' && !lightbox.hidden) closeLightbox();
    });
  }

  /* ---------- 4. 复制文章链接 ---------- */
  var copyBtn = $('[data-copy-link]');
  if (copyBtn) {
    copyBtn.addEventListener('click', function () {
      var url = window.location.href;
      var done = function () { showToast('链接已复制'); };
      var fail = function () { showToast('复制失败，请手动复制地址栏'); };

      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(url).then(done, fail);
      } else {
        var input = document.createElement('textarea');
        input.value = url;
        input.style.position = 'fixed';
        input.style.opacity = '0';
        document.body.appendChild(input);
        input.select();
        try {
          document.execCommand('copy') ? done() : fail();
        } catch (err) {
          fail();
        }
        document.body.removeChild(input);
      }
    });
  }

  /* ---------- 5. 订阅表单（仅前端演示，不会真的发送邮件） ---------- */
  $all('[data-subscribe]').forEach(function (form) {
    var hint = $('[data-subscribe-hint]', form.parentNode) || null;
    form.addEventListener('submit', function (event) {
      event.preventDefault();
      var input = $('input[type="email"]', form);
      var value = input ? input.value.trim() : '';
      var valid = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(value);
      var message = valid ? '已记录，更新会发到 ' + value : '请输入有效的邮箱地址。';
      if (hint) hint.textContent = message;
      if (valid) form.reset();
    });
  });

  /* ---------- 6. 登录 / 注册表单 ---------- */
  var EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;
  var ASCII_EMAIL_RE = /^[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,}$/;
  var USERNAME_RE = /^[\w\u4e00-\u9fff]{3,20}$/;

  /* 邮箱必须是英文（ASCII）地址 */
  function emailMessage(value) {
    var email = (value || '').trim();
    if (!email) return '请填写邮箱。';
    if (/[^\x00-\x7F]/.test(email)) return '邮箱只能使用英文、数字和常见符号，不能包含中文。';
    if (!EMAIL_RE.test(email) || !ASCII_EMAIL_RE.test(email)) {
      return '邮箱格式不正确，例如 name@example.com。';
    }
    return '';
  }

  function fieldOf(input) {
    return input.closest('.field');
  }

  function clearError(input) {
    input.classList.remove('has-error', 'is-ok');
    var field = fieldOf(input);
    if (!field) return;
    var own = field.querySelector('[data-js-error]');
    if (own) own.remove();
  }

  function setError(input, message) {
    input.classList.add('has-error');
    var field = fieldOf(input);
    if (!field) return;
    field.querySelectorAll('[data-js-error]').forEach(function (el) { el.remove(); });
    var el = document.createElement('p');
    el.className = 'field-error';
    el.setAttribute('data-js-error', '1');
    el.textContent = message;
    var anchor = field.querySelector('.strength') || field.querySelector('.field-hint');
    if (anchor && anchor.parentNode === field && anchor.classList.contains('strength')) {
      field.appendChild(el);
    } else {
      field.appendChild(el);
    }
  }

  function setOk(input) {
    input.classList.remove('has-error');
    input.classList.add('is-ok');
    var field = fieldOf(input);
    var own = field && field.querySelector('[data-js-error]');
    if (own) own.remove();
  }

  /* 密码显示 / 隐藏 */
  $all('[data-toggle-password]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      var target = document.getElementById(btn.getAttribute('data-target'));
      if (!target) return;
      var showing = target.type === 'text';
      target.type = showing ? 'password' : 'text';
      btn.textContent = showing ? '显示' : '隐藏';
      btn.setAttribute('aria-pressed', showing ? 'false' : 'true');
      target.focus();
    });
  });

  /* 图形验证码：换一张 + 按类型过滤输入（登录纯数字，注册字母+数字） */
  var captchaInput = $('#id_captcha');
  var captchaImg = $('#captchaImg');
  var captchaMode = (captchaInput && captchaInput.getAttribute('data-captcha-mode')) || 'digits';
  var captchaLength = (captchaInput && parseInt(captchaInput.getAttribute('maxlength'), 10)) || 4;

  function refreshCaptcha() {
    if (!captchaImg) return;
    var base = captchaImg.getAttribute('data-refresh-url') || '/accounts/captcha/?refresh=1';
    captchaImg.src = base + (base.indexOf('?') > -1 ? '&' : '?') + 't=' + Date.now();
    if (captchaInput) {
      captchaInput.value = '';
      clearError(captchaInput);
      captchaInput.focus();
    }
  }

  $all('[data-captcha-refresh]').forEach(function (btn) {
    btn.addEventListener('click', refreshCaptcha);
  });

  function cleanCaptcha(value) {
    var cleaned = captchaMode === 'alnum'
      ? String(value).replace(/[^A-Za-z0-9]/g, '').toUpperCase()
      : String(value).replace(/\D/g, '');
    return cleaned.slice(0, captchaLength);
  }

  if (captchaInput) {
    captchaInput.addEventListener('input', function () {
      var cleaned = cleanCaptcha(this.value);
      if (cleaned !== this.value) this.value = cleaned;
      clearError(this);
    });
  }

  /* 注册页密码强度条 */
  var strengthBox = $('[data-strength]');
  var pwdInput = $('#id_password1');

  if (strengthBox && pwdInput) {
    var strengthText = $('[data-strength-text]', strengthBox);

    var scorePassword = function (value) {
      if (!value) return 0;
      var score = 0;
      if (value.length >= 8) score += 1;
      if (value.length >= 12) score += 1;
      if (/[A-Za-z]/.test(value) && /\d/.test(value)) score += 1;
      if (/[^A-Za-z0-9]/.test(value)) score += 1;
      return Math.min(score, 4);
    };

    var LABELS = ['', '偏弱', '一般', '不错', '很强'];

    var updateStrength = function () {
      var score = scorePassword(pwdInput.value);
      if (!pwdInput.value) {
        strengthBox.hidden = true;
        strengthBox.removeAttribute('data-level');
        return;
      }
      strengthBox.hidden = false;
      strengthBox.setAttribute('data-level', String(score));
      strengthText.textContent = '密码强度：' + LABELS[score];
    };

    pwdInput.addEventListener('input', updateStrength);
    updateStrength();
  }

  /* 表单通用：失焦校验 + 提交拦截 */
  function bindLive(input, validator) {
    if (!input) return;
    input.addEventListener('blur', function () {
      var message = validator(input.value.trim());
      if (message) setError(input, message);
      else if (input.value.trim()) setOk(input);
    });
    input.addEventListener('input', function () {
      clearError(input);
    });
  }

  var loginForm = $('#loginForm');
  if (loginForm) {
    var loginUser = $('#id_username', loginForm);
    var loginPass = $('#id_password', loginForm);

    if (loginUser) {
      bindLive(loginUser, function (value) {
        if (!value) return '请输入用户名或邮箱。';
        if (value.indexOf('@') > -1 && !EMAIL_RE.test(value)) return '邮箱格式不正确。';
        return '';
      });
    }
    if (loginPass) {
      bindLive(loginPass, function (value) {
        return value ? '' : '请输入密码。';
      });
    }
    if (captchaInput) {
      bindLive(captchaInput, function (value) {
        if (!value) return '请输入数字验证码。';
        if (!/^\d{4}$/.test(value)) return '验证码为 4 位数字。';
        return '';
      });
    }

    loginForm.addEventListener('submit', function (event) {
      var messages = [];
      if (loginUser && !loginUser.value.trim()) {
        setError(loginUser, '请输入用户名或邮箱。');
        messages.push(loginUser);
      }
      if (loginPass && !loginPass.value) {
        setError(loginPass, '请输入密码。');
        messages.push(loginPass);
      }
      if (captchaInput) {
        var captchaValue = captchaInput.value.trim();
        if (!captchaValue) {
          setError(captchaInput, '请输入数字验证码。');
          messages.push(captchaInput);
        } else if (!/^\d{4}$/.test(captchaValue)) {
          setError(captchaInput, '验证码为 4 位数字。');
          messages.push(captchaInput);
        }
      }
      if (messages.length) {
        event.preventDefault();
        messages[0].focus();
      }
    });
  }

  var registerForm = $('#registerForm');
  if (registerForm) {
    var regUser = $('#id_username');
    var regEmail = $('#id_email');
    var regPwd1 = $('#id_password1');
    var regPwd2 = $('#id_password2');
    var regAgree = $('#id_agree');
    var emailCodeInput = $('#id_email_code');
    var sendCodeBtn = $('#sendEmailCode');
    var emailCodeStatus = $('#emailCodeStatus');
    var codeTimer = null;
    var codeDefaultText = sendCodeBtn ? sendCodeBtn.textContent.trim() : '获取验证码';

    function setEmailStatus(text, isError) {
      if (!emailCodeStatus) return;
      emailCodeStatus.textContent = text || '';
      emailCodeStatus.hidden = !text;
      emailCodeStatus.classList.toggle('is-error', !!isError);
      emailCodeStatus.classList.toggle('is-ok', !isError && !!text);
    }

    function startCooldown(seconds) {
      if (!sendCodeBtn) return;
      if (codeTimer) {
        clearInterval(codeTimer);
        codeTimer = null;
      }
      var left = Math.max(parseInt(seconds, 10) || 0, 0);
      if (!left) {
        sendCodeBtn.disabled = false;
        sendCodeBtn.textContent = codeDefaultText;
        return;
      }
      sendCodeBtn.disabled = true;
      sendCodeBtn.textContent = left + ' 秒后重发';
      codeTimer = setInterval(function () {
        left -= 1;
        if (left <= 0) {
          clearInterval(codeTimer);
          codeTimer = null;
          sendCodeBtn.disabled = false;
          sendCodeBtn.textContent = codeDefaultText;
        } else {
          sendCodeBtn.textContent = left + ' 秒后重发';
        }
      }, 1000);
    }

    if (sendCodeBtn && regEmail) {
      var csrfField = document.querySelector('[name=csrfmiddlewaretoken]');
      sendCodeBtn.addEventListener('click', function () {
        if (sendCodeBtn.disabled) return;
        var email = regEmail.value.trim();
        var message = emailMessage(email);
        if (message) {
          setError(regEmail, message);
          regEmail.focus();
          return;
        }

        var url = sendCodeBtn.getAttribute('data-send-url') || '/accounts/register/code/';
        sendCodeBtn.disabled = true;
        sendCodeBtn.textContent = '发送中…';
        fetch(url, {
          method: 'POST',
          credentials: 'same-origin',
          headers: {
            'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8',
            'X-CSRFToken': csrfField ? csrfField.value : '',
            'X-Requested-With': 'XMLHttpRequest'
          },
          body: 'email=' + encodeURIComponent(email)
        }).then(function (response) {
          return response.json().then(function (data) {
            return { ok: response.ok && data.ok, data: data };
          });
        }).then(function (result) {
          if (result.ok) {
            setEmailStatus(result.data.message, false);
            startCooldown(result.data.cooldown || 60);
            if (emailCodeInput) emailCodeInput.focus();
          } else {
            setEmailStatus((result.data && result.data.message) || '发送失败，请稍后重试。', true);
            startCooldown((result.data && result.data.cooldown) || 0);
          }
        }).catch(function () {
          setEmailStatus('网络异常，请稍后再试。', true);
          startCooldown(0);
        });
      });
    }

    if (emailCodeInput) {
      emailCodeInput.addEventListener('input', function () {
        var digits = this.value.replace(/\D/g, '').slice(0, 6);
        if (digits !== this.value) this.value = digits;
        clearError(this);
      });
    }

    bindLive(regUser, function (value) {
      if (!value) return '请填写用户名。';
      if (!USERNAME_RE.test(value)) return '用户名需为 3-20 位中文、字母、数字或下划线。';
      return '';
    });

    bindLive(regEmail, function (value) {
      return emailMessage(value);
    });

    bindLive(regPwd1, function (value) {
      if (!value) return '请设置密码。';
      if (value.length < 8) return '密码至少 8 位。';
      if (!/[A-Za-z]/.test(value) || !/\d/.test(value)) return '密码需同时包含字母和数字。';
      return '';
    });

    bindLive(regPwd2, function (value) {
      if (!value) return '请再次输入密码。';
      if (regPwd1 && value !== regPwd1.value) return '两次输入的密码不一致。';
      return '';
    });

    bindLive(emailCodeInput, function (value) {
      if (!value) return '请输入邮箱验证码。';
      if (!/^\d{6}$/.test(value)) return '验证码为 6 位数字。';
      return '';
    });

    if (captchaInput) {
      bindLive(captchaInput, function (value) {
        if (!value) return '请输入字母+数字验证码。';
        if (!/^[A-Za-z0-9]{4}$/.test(value)) return '验证码为 4 位字母或数字。';
        return '';
      });
    }

    if (regPwd1) {
      regPwd1.addEventListener('input', function () {
        if (regPwd2 && regPwd2.value) clearError(regPwd2);
      });
    }

    registerForm.addEventListener('submit', function (event) {
      var checks = [
        [regUser, function (value) {
          if (!value) return '请填写用户名。';
          if (!USERNAME_RE.test(value)) return '用户名需为 3-20 位中文、字母、数字或下划线。';
          return '';
        }],
        [regEmail, function (value) {
          return emailMessage(value);
        }],
        [emailCodeInput, function (value) {
          if (!value) return '请输入邮箱验证码。';
          if (!/^\d{6}$/.test(value)) return '验证码为 6 位数字。';
          return '';
        }],
        [captchaInput, function (value) {
          if (!value) return '请输入字母+数字验证码。';
          if (!/^[A-Za-z0-9]{4}$/.test(value)) return '验证码为 4 位字母或数字。';
          return '';
        }],
        [regPwd1, function (value) {
          if (!value) return '请设置密码。';
          if (value.length < 8) return '密码至少 8 位。';
          if (!/[A-Za-z]/.test(value) || !/\d/.test(value)) return '密码需同时包含字母和数字。';
          return '';
        }],
        [regPwd2, function (value) {
          if (!value) return '请再次输入密码。';
          if (regPwd1 && value !== regPwd1.value) return '两次输入的密码不一致。';
          return '';
        }]
      ];

      var firstBad = null;

      checks.forEach(function (pair) {
        var input = pair[0];
        if (!input) return;
        var message = pair[1](input.value.trim());
        if (message) {
          setError(input, message);
          if (!firstBad) firstBad = input;
        }
      });

      if (regAgree && !regAgree.checked) {
        var agreeField = fieldOf(regAgree);
        if (agreeField && !agreeField.querySelector('[data-js-error]')) {
          var tip = document.createElement('p');
          tip.className = 'field-error';
          tip.setAttribute('data-js-error', '1');
          tip.textContent = '请先阅读并勾选同意用户协议。';
          agreeField.appendChild(tip);
        }
        if (!firstBad) firstBad = regAgree;
      }

      if (firstBad) {
        event.preventDefault();
        firstBad.focus();
        return;
      }

      var submitBtn = $('button[type="submit"]', registerForm);
      if (submitBtn) {
        submitBtn.disabled = true;
        submitBtn.textContent = submitBtn.getAttribute('data-submit-text') || '提交中…';
      }
    });
  }

  /* 忘记密码页：发邮箱验证码 + 新密码校验 */
  var resetForm = $('#resetForm');
  if (resetForm) {
    var resetEmail = $('#id_email');
    var resetCode = $('#id_email_code');
    var resetSendBtn = $('#sendEmailCode');
    var resetStatus = $('#emailCodeStatus');
    var resetPwd1 = $('#id_password1');
    var resetPwd2 = $('#id_password2');
    var resetTimer = null;
    var resetBtnText = resetSendBtn ? resetSendBtn.textContent.trim() : '获取验证码';

    function setResetStatus(text, isError) {
      if (!resetStatus) return;
      resetStatus.textContent = text || '';
      resetStatus.hidden = !text;
      resetStatus.classList.toggle('is-error', !!isError);
      resetStatus.classList.toggle('is-ok', !isError && !!text);
    }

    function startResetCooldown(seconds) {
      if (!resetSendBtn) return;
      if (resetTimer) {
        clearInterval(resetTimer);
        resetTimer = null;
      }
      var left = Math.max(parseInt(seconds, 10) || 0, 0);
      if (!left) {
        resetSendBtn.disabled = false;
        resetSendBtn.textContent = resetBtnText;
        return;
      }
      resetSendBtn.disabled = true;
      resetSendBtn.textContent = left + ' 秒后重发';
      resetTimer = setInterval(function () {
        left -= 1;
        if (left <= 0) {
          clearInterval(resetTimer);
          resetTimer = null;
          resetSendBtn.disabled = false;
          resetSendBtn.textContent = resetBtnText;
        } else {
          resetSendBtn.textContent = left + ' 秒后重发';
        }
      }, 1000);
    }

    if (resetSendBtn && resetEmail) {
      var resetCsrf = document.querySelector('[name=csrfmiddlewaretoken]');
      resetSendBtn.addEventListener('click', function () {
        if (resetSendBtn.disabled) return;
        var email = resetEmail.value.trim();
        var message = emailMessage(email);
        if (message) {
          setError(resetEmail, message);
          resetEmail.focus();
          return;
        }

        var url = resetSendBtn.getAttribute('data-send-url') || '/accounts/password-reset/code/';
        resetSendBtn.disabled = true;
        resetSendBtn.textContent = '发送中…';
        fetch(url, {
          method: 'POST',
          credentials: 'same-origin',
          headers: {
            'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8',
            'X-CSRFToken': resetCsrf ? resetCsrf.value : '',
            'X-Requested-With': 'XMLHttpRequest'
          },
          body: 'email=' + encodeURIComponent(email)
        }).then(function (response) {
          return response.json().then(function (data) {
            return { ok: response.ok && data.ok, data: data };
          });
        }).then(function (result) {
          if (result.ok) {
            setResetStatus(result.data.message, false);
            startResetCooldown(result.data.cooldown || 30);
            if (resetCode) resetCode.focus();
          } else {
            setResetStatus((result.data && result.data.message) || '发送失败，请稍后重试。', true);
            startResetCooldown((result.data && result.data.cooldown) || 0);
          }
        }).catch(function () {
          setResetStatus('网络异常，请稍后再试。', true);
          startResetCooldown(0);
        });
      });
    }

    if (resetCode) {
      resetCode.addEventListener('input', function () {
        var digits = this.value.replace(/\D/g, '').slice(0, 6);
        if (digits !== this.value) this.value = digits;
        clearError(this);
      });
    }

    bindLive(resetEmail, function (value) {
      return emailMessage(value);
    });

    bindLive(resetCode, function (value) {
      if (!value) return '请输入邮箱验证码。';
      if (!/^\d{6}$/.test(value)) return '验证码为 6 位数字。';
      return '';
    });

    bindLive(resetPwd1, function (value) {
      if (!value) return '请设置新密码。';
      if (value.length < 8) return '新密码至少 8 位。';
      if (!/[A-Za-z]/.test(value) || !/\d/.test(value)) return '新密码需同时包含字母和数字。';
      return '';
    });

    bindLive(resetPwd2, function (value) {
      if (!value) return '请再次输入新密码。';
      if (resetPwd1 && value !== resetPwd1.value) return '两次输入的新密码不一致。';
      return '';
    });

    if (captchaInput) {
      bindLive(captchaInput, function (value) {
        if (!value) return '请输入字母+数字验证码。';
        if (!/^[A-Za-z0-9]{4}$/.test(value)) return '验证码为 4 位字母或数字。';
        return '';
      });
    }

    if (resetPwd1) {
      resetPwd1.addEventListener('input', function () {
        if (resetPwd2 && resetPwd2.value) clearError(resetPwd2);
      });
    }

    resetForm.addEventListener('submit', function (event) {
      var checks = [
        [resetEmail, function (value) {
          return emailMessage(value);
        }],
        [resetCode, function (value) {
          if (!value) return '请输入邮箱验证码。';
          if (!/^\d{6}$/.test(value)) return '验证码为 6 位数字。';
          return '';
        }],
        [resetPwd1, function (value) {
          if (!value) return '请设置新密码。';
          if (value.length < 8) return '新密码至少 8 位。';
          if (!/[A-Za-z]/.test(value) || !/\d/.test(value)) return '新密码需同时包含字母和数字。';
          return '';
        }],
        [resetPwd2, function (value) {
          if (!value) return '请再次输入新密码。';
          if (resetPwd1 && value !== resetPwd1.value) return '两次输入的新密码不一致。';
          return '';
        }],
        [captchaInput, function (value) {
          if (!value) return '请输入字母+数字验证码。';
          if (!/^[A-Za-z0-9]{4}$/.test(value)) return '验证码为 4 位字母或数字。';
          return '';
        }]
      ];

      var firstBad = null;

      checks.forEach(function (pair) {
        var input = pair[0];
        if (!input) return;
        var message = pair[1](input.value.trim());
        if (message) {
          setError(input, message);
          if (!firstBad) firstBad = input;
        }
      });

      if (firstBad) {
        event.preventDefault();
        firstBad.focus();
        return;
      }

      var resetSubmit = $('button[type="submit"]', resetForm);
      if (resetSubmit) {
        resetSubmit.disabled = true;
        resetSubmit.textContent = resetSubmit.getAttribute('data-submit-text') || '提交中…';
      }
    });
  }

  var profilePwdForm = $('#passwordChangeForm');
  if (profilePwdForm) {
    var profileOldPwd = $('#id_old_password', profilePwdForm);
    var profilePwd1 = $('#id_password1', profilePwdForm);
    var profilePwd2 = $('#id_password2', profilePwdForm);

    bindLive(profileOldPwd, function (value) {
      return value ? '' : '请输入当前密码。';
    });
    bindLive(profilePwd1, function (value) {
      if (!value) return '请设置新密码。';
      if (value.length < 8) return '新密码至少 8 位。';
      if (value.length > 32) return '新密码最多 32 位。';
      if (!/[A-Za-z]/.test(value) || !/\d/.test(value)) return '新密码需同时包含字母和数字。';
      if (profileOldPwd && value === profileOldPwd.value) return '新密码不能与当前密码相同。';
      return '';
    });
    bindLive(profilePwd2, function (value) {
      if (!value) return '请再次输入新密码。';
      if (profilePwd1 && value !== profilePwd1.value) return '两次输入的新密码不一致。';
      return '';
    });

    profilePwdForm.addEventListener('submit', function (event) {
      var checks = [
        [profileOldPwd, function (value) {
          return value ? '' : '请输入当前密码。';
        }],
        [profilePwd1, function (value) {
          if (!value) return '请设置新密码。';
          if (value.length < 8) return '新密码至少 8 位。';
          if (value.length > 32) return '新密码最多 32 位。';
          if (!/[A-Za-z]/.test(value) || !/\d/.test(value)) return '新密码需同时包含字母和数字。';
          if (profileOldPwd && value === profileOldPwd.value) return '新密码不能与当前密码相同。';
          return '';
        }],
        [profilePwd2, function (value) {
          if (!value) return '请再次输入新密码。';
          if (profilePwd1 && value !== profilePwd1.value) return '两次输入的新密码不一致。';
          return '';
        }]
      ];

      var firstBad = null;
      checks.forEach(function (pair) {
        var input = pair[0];
        if (!input) return;
        var message = pair[1](input.value.trim());
        if (message) {
          setError(input, message);
          if (!firstBad) firstBad = input;
        }
      });

      if (firstBad) {
        event.preventDefault();
        firstBad.focus();
        return;
      }

      var profileSubmit = $('button[type="submit"]', profilePwdForm);
      if (profileSubmit) {
        profileSubmit.disabled = true;
        profileSubmit.textContent = profileSubmit.getAttribute('data-submit-text') || '保存中…';
      }
    });
  }

  if (loginForm) {
    loginForm.addEventListener('submit', function () {
      var submitBtn = $('button[type="submit"]', loginForm);
      if (submitBtn && !submitBtn.disabled) {
        submitBtn.textContent = submitBtn.getAttribute('data-submit-text') || '登录中…';
        submitBtn.disabled = true;
      }
    });
  }

  /* 服务端报错时滚动到第一个错误处，方便看到提示 */
  var serverError = $('.field-error:not([data-js-error]), .form-alert');
  if (serverError) {
    var target = serverError.closest('.field') || serverError;
    if (target && target.getBoundingClientRect().top < 0) {
      target.scrollIntoView({ block: 'center', behavior: 'smooth' });
    }
  }
})();
