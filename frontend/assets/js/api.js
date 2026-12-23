/* 与 Django JSON API 通信的薄封装：标签页 Token + CSRF + 统一错误。 */
(function (global) {
  'use strict';

  var csrfReady = false;
  var TAB_TOKEN_KEY = 'blog.authToken';
  var TAB_USER_KEY = 'blog.authUser';

  if (global.opener && global.sessionStorage) {
    var copiedKeys = [];
    for (var storageIndex = 0; storageIndex < global.sessionStorage.length; storageIndex += 1) {
      var storageKey = global.sessionStorage.key(storageIndex);
      if (storageKey && (storageKey === TAB_TOKEN_KEY || storageKey === TAB_USER_KEY
          || storageKey === 'grant_session_v2'
          || storageKey.indexOf('grant_token_v2:') === 0)) {
        copiedKeys.push(storageKey);
      }
    }
    copiedKeys.forEach(function (key) { global.sessionStorage.removeItem(key); });
    global.opener = null;
  }

  // 接口根地址：
  // 1) 页面由 Django 的 /app/ 托管 —— 同源，留空；
  // 2) frontend/ 单独挂在别的端口（如 Live Server 5500）—— 默认指向同主机 8000，
  //    也可用 ?api=http://127.0.0.1:8000 显式指定，?api=same 清除记忆值。
  var API_BASE = (function () {
    var path = global.location.pathname || '';
    if (path.indexOf('/app/') === 0) {
      try { global.localStorage.removeItem('blog.apiBase'); } catch (e) { /* 忽略 */ }
      return '';
    }

    var query = '';
    try {
      query = new URLSearchParams(global.location.search).get('api') || '';
    } catch (e) { query = ''; }

    if (query === 'same') {
      try { global.localStorage.removeItem('blog.apiBase'); } catch (e) { /* 忽略 */ }
      return '';
    }
    if (query) {
      query = query.replace(/\/+$/, '');
      try { global.localStorage.setItem('blog.apiBase', query); } catch (e) { /* 忽略 */ }
      return query;
    }

    if (global.BLOG_API_BASE) return String(global.BLOG_API_BASE).replace(/\/+$/, '');

    var stored = '';
    try { stored = global.localStorage.getItem('blog.apiBase') || ''; } catch (e) { stored = ''; }
    if (stored) return stored.replace(/\/+$/, '');

    // 单独静态预览时的兜底：同主机、后端默认 8000 端口
    if (/^https?:$/.test(global.location.protocol) && global.location.port
        && global.location.port !== '8000') {
      return global.location.protocol + '//' + global.location.hostname + ':8000';
    }
    return '';
  })();

  function getCookie(name) {
    var pairs = document.cookie ? document.cookie.split(';') : [];
    for (var i = 0; i < pairs.length; i += 1) {
      var part = pairs[i].trim();
      if (part.indexOf(name + '=') === 0) return decodeURIComponent(part.slice(name.length + 1));
    }
    return '';
  }

  function getTabToken() {
    return global.sessionStorage.getItem(TAB_TOKEN_KEY) || '';
  }

  function setTabSession(token, user) {
    if (!token || !user || !user.id) throw new Error('登录响应缺少有效会话信息。');
    global.sessionStorage.setItem(TAB_USER_KEY, JSON.stringify(user));
    global.sessionStorage.setItem(TAB_TOKEN_KEY, token);
  }

  function clearTabSession() {
    global.sessionStorage.removeItem(TAB_TOKEN_KEY);
    global.sessionStorage.removeItem(TAB_USER_KEY);
  }

  function clearBillTabSession() {
    var tokenKeys = [];
    for (var storageIndex = 0; storageIndex < global.sessionStorage.length; storageIndex += 1) {
      var key = global.sessionStorage.key(storageIndex);
      if (key && key.indexOf('grant_token_v2:') === 0) tokenKeys.push(key);
    }
    tokenKeys.forEach(function (key) { global.sessionStorage.removeItem(key); });
    global.sessionStorage.removeItem('grant_session_v2');
  }

  function logout() {
    var usesBillSession = !getTabToken();
    var token = usesBillSession ? getBillToken() : getTabToken();
    return request('/api/auth/logout/', { method: 'POST', authToken: token }).then(function (data) {
      if (usesBillSession) clearBillTabSession();
      else clearTabSession();
      return data;
    }, function (error) {
      if (usesBillSession) clearBillTabSession();
      else clearTabSession();
      throw error;
    });
  }

  // 账单端 Token 只从当前标签页会话读取。
  function getBillToken() {
    try {
      var raw = global.sessionStorage.getItem('grant_session_v2');
      if (!raw) return '';
      var session = JSON.parse(raw);
      if (session && session.id) {
        return global.sessionStorage.getItem('grant_token_v2:' + session.id) || '';
      }
    } catch (e) {}
    return '';
  }

  function ApiError(message, status, errors, data) {
    this.name = 'ApiError';
    this.message = message;
    this.status = status || 0;
    this.errors = errors || null;
    this.data = data || null;
  }
  ApiError.prototype = Object.create(Error.prototype);
  ApiError.prototype.constructor = ApiError;

  function request(path, options) {
    options = options || {};
    var init = {
      method: options.method || 'GET',
      credentials: 'include',
      headers: { Accept: 'application/json', 'X-Auth-Scope': 'tab' },
      cache: 'no-store'
    };
    var tabToken = options.authToken || getTabToken();
    if (tabToken) init.headers.Authorization = 'Token ' + tabToken;

    if (options.body !== undefined) {
      init.headers['Content-Type'] = 'application/json; charset=UTF-8';
      init.body = JSON.stringify(options.body);
    }
    if (init.method !== 'GET' && init.method !== 'HEAD') {
      var token = getCookie('csrftoken');
      if (token) init.headers['X-CSRFToken'] = token;
    }
    // 统一用户中心：没有博客标签页令牌时，可回退到本标签页的记账本令牌。
    var isMeEndpoint = path.indexOf('/api/me/') === 0 || path.indexOf('/api/v1/me/') === 0;
    if (isMeEndpoint && !tabToken) {
      var billToken = getBillToken();
      if (billToken) init.headers['Authorization'] = 'Token ' + billToken;
    }

    return fetch(API_BASE + path, init).then(function (response) {
      var type = response.headers.get('content-type') || '';
      if (type.indexOf('application/json') === -1) {
        var hint = response.status === 404
          ? '接口地址不存在。请先用 python manage.py runserver 启动后端，再访问 http://127.0.0.1:8000/app/ 下的页面。'
          : '接口返回异常（HTTP ' + response.status + '）。';
        throw new ApiError(hint, response.status);
      }
      return response.json().then(function (data) {
        if (!response.ok || data.ok === false) {
          // 后端错误体有两种约定：站点接口用 message/errors，v1 账单接口用 detail。
          // 这里按 message → detail → errors 兜底，避免真实原因被通用提示遮蔽。
          var detail = data.detail;
          if (Array.isArray(detail)) detail = detail.join('；');
          else if (detail && typeof detail === 'object') detail = JSON.stringify(detail);
          throw new ApiError(data.message || detail || '请求没有成功', response.status,
            data.errors || data.field_errors, data);
        }
        return data;
      });
    }, function () {
      // 页面被直接双击打开（file://）、后端没启动，或跨端口但没配好接口地址时，fetch 会失败
      throw new ApiError('连不上后端接口。请先启动 Django，再通过 http://127.0.0.1:8000/app/ 访问页面；'
        + '若 frontend/ 单独挂在别的端口，请在地址后加 ?api=http://127.0.0.1:8000。', 0);
    });
  }

  function ensureCsrf() {
    if (csrfReady && getCookie('csrftoken')) return Promise.resolve();
    return request('/api/csrf/').then(function () {
      csrfReady = true;
    }).catch(function () {
      // 拿不到 token 时仍可继续：GET 不需要，POST 会由后端返回 403
    });
  }

  function captchaUrl(kind, options) {
    options = options || {};
    var query = ['kind=' + encodeURIComponent(kind)];
    if (options.refresh) query.push('refresh=1');
    query.push('t=' + Date.now());
    return API_BASE + '/api/captcha/?' + query.join('&');
  }

  global.API = {
    base: API_BASE,
    get: function (path) { return request(path); },
    post: function (path, body) { return request(path, { method: 'POST', body: body || {} }); },
    logout: logout,
    setTabSession: setTabSession,
    clearTabSession: clearTabSession,
    request: request,
    ensureCsrf: ensureCsrf,
    captchaUrl: captchaUrl,
    ApiError: ApiError
  };
}(window));
