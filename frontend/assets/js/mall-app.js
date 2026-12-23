/* 商城 SPA 渲染层：按 body[data-page] 分派到各页面，复用 UI 的转义/资源/状态提示。
 * 账号体系与博客统一：登录 / 注册 / 重置密码使用博客 Django 干净路由与 /api/auth/*，
 * 商城接口 /mall/api/* 直接读取博客前台登录态，头部与购物车等仍走 MallAPI。
 */
(function (global) {
  'use strict';

  var API = global.API;
  var UI = global.UI;
  var MallAPI = global.MallAPI;

  // ---------------------------------------------------------- 路由与工具

  var P = {
    index: '/',
    gallery: '/gallery/',
    about: '/about/',
    news: '/news/',
    culture: '/culture/',
    search: '/search/',
    mall: '/mall/',
    shop: 'mall-shop.html',
    product: 'mall-product.html',
    cart: 'mall-cart.html',
    checkout: 'mall-checkout.html',
    profile: '/accounts/profile/',
    login: '/accounts/login/',
    register: '/accounts/register/',
    bill: '/bill/'
  };

  function page(name, query) {
    var url = P[name];
    if (query) url += '?' + query;
    return url;
  }

  /** 博客登录 / 注册页地址；带 next 时登录后回到指定商城页面。 */
  function authUrl(name, next) {
    var url = P[name];
    if (next) url += (url.indexOf('?') >= 0 ? '&' : '?') + 'next=' + encodeURIComponent(next);
    return url;
  }

  function currentPath() {
    return global.location.pathname + global.location.search;
  }

  function qs(name) {
    try {
      return new URLSearchParams(global.location.search).get(name) || '';
    } catch (e) { return ''; }
  }

  function esc(value) { return UI.esc(value); }
  function asset(url) { return UI.asset(url); }
  function money(value) { return '¥' + Number(value || 0).toFixed(2); }

  // ---------------------------------------------------------- 省市区三级联动

  function regionData() { return global.REGION_DATA || {}; }

  function optionList(items, current) {
    var opts = (items || []).slice();
    if (current && opts.indexOf(current) < 0) opts.unshift(current);
    var html = '<option value="">请选择</option>';
    opts.forEach(function (v) {
      html += '<option value="' + esc(v) + '"' + (v === current ? ' selected' : '') + '>' + esc(v) + '</option>';
    });
    return html;
  }

  function regionSelectsHtml() {
    var provinces = Object.keys(regionData());
    return '' +
      '<div class="field"><label for="id_province">省</label>' +
        '<select class="field-input" id="id_province" name="province">' + optionList(provinces, '') + '</select></div>' +
      '<div class="field"><label for="id_city">市</label>' +
        '<select class="field-input" id="id_city" name="city" disabled>' + optionList([], '') + '</select></div>' +
      '<div class="field"><label for="id_district">区/县</label>' +
        '<select class="field-input" id="id_district" name="district" disabled>' + optionList([], '') + '</select></div>';
  }

  /** 绑定省市区级联；prefill 可带 province/city/district 回填（编辑地址用）。 */
  function bindRegionSelects(scope, prefill) {
    var data = regionData();
    var provEl = scope.querySelector('#id_province');
    var cityEl = scope.querySelector('#id_city');
    var distEl = scope.querySelector('#id_district');
    if (!provEl || !cityEl || !distEl) return;

    function fillCity(province, keep) {
      var cities = province && data[province] ? Object.keys(data[province]) : [];
      cityEl.innerHTML = optionList(cities, keep || '');
      cityEl.disabled = !cities.length;
    }
    function fillDistrict(city, keep) {
      var province = provEl.value;
      var districts = province && city && data[province] && data[province][city] ? data[province][city] : [];
      distEl.innerHTML = optionList(districts, keep || '');
      distEl.disabled = !districts.length;
    }

    provEl.addEventListener('change', function () { fillCity(provEl.value); fillDistrict(cityEl.value); });
    cityEl.addEventListener('change', function () { fillDistrict(cityEl.value); });

    if (prefill && prefill.province) {
      provEl.value = prefill.province;
      fillCity(prefill.province, prefill.city);
      fillDistrict(prefill.city, prefill.district);
    } else {
      // 新增地址：清空并禁用市 / 区，避免残留上一次编辑的选项
      provEl.value = '';
      cityEl.innerHTML = optionList([], '');
      cityEl.disabled = true;
      distEl.innerHTML = optionList([], '');
      distEl.disabled = true;
    }
  }

  function root() { return document.getElementById('pageRoot'); }
  function mount(html) { var el = root(); if (el) el.innerHTML = html; }

  var state = { me: null, authenticated: false, cartCount: 0 };

  // ---------------------------------------------------------- 消息提示

  function flash(message, isError) {
    var box = root();
    if (!box) return;
    var old = box.querySelector('.mall-flash');
    if (old) old.remove();
    if (!message) return;
    var node = document.createElement('p');
    node.className = 'mall-flash' + (isError ? ' is-error' : ' is-ok');
    node.setAttribute('role', 'alert');
    node.textContent = message;
    box.insertBefore(node, box.firstChild);
    if (!isError) {
      setTimeout(function () { if (node.parentNode) node.parentNode.removeChild(node); }, 2600);
    }
  }

  // ---------------------------------------------------------- 头部 / 页脚

  // 记账本 H5 入口（/bill/），全站导航可见
  function crossLink() {
    return '<a href="' + P.bill + '" class="nav-link">备忘录</a>';
  }

  function mallActive() {
    var n = document.body.dataset.nav || '';
    return ['shop', 'product', 'cart', 'checkout'].indexOf(n) >= 0 ? ' is-active' : '';
  }

  function renderHeader() {
    return '' +
      '<header class="site-header" id="siteHeader">' +
        '<div class="container header-inner">' +
          '<a class="brand" href="' + P.index + '">' +
            '<img class="brand-mark" src="/assets/img/logo.jpg" alt="匡">' +
            '<span class="brand-text"><strong>商城</strong><small>SHOP</small></span>' +
          '</a>' +
          '<button class="nav-toggle" id="navToggle" type="button" aria-expanded="false" ' +
            'aria-controls="navPanel" aria-label="展开菜单"><span></span><span></span><span></span></button>' +
          '<div class="nav-panel" id="navPanel">' +
            '<nav class="main-nav" aria-label="主导航">' +
              '<a href="' + P.index + '" class="nav-link' + (document.body.dataset.nav === 'index' ? ' is-active' : '') + '">首页</a>' +
              '<a href="' + P.gallery + '" class="nav-link">图片</a>' +
              '<a href="' + P.about + '" class="nav-link">简介</a>' +
              '<a href="' + P.news + '" class="nav-link">新闻</a>' +
              '<a href="' + P.culture + '" class="nav-link">文化</a>' +
              '<button type="button" class="nav-link" data-contact-open>留言</button>' +
              '<a href="' + P.mall + '" class="nav-link' + mallActive() + '">小店</a>' +
              crossLink() +
            '</nav>' +
            '<div class="header-tools">' +
              '<form class="header-search" action="' + P.search + '" method="get" role="search">' +
                '<input type="search" name="q" placeholder="搜索文章" aria-label="搜索文章">' +
                '<button type="submit" aria-label="搜索">' +
                  '<svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true">' +
                    '<circle cx="11" cy="11" r="7" fill="none" stroke="currentColor" stroke-width="2"/>' +
                    '<path d="M16.5 16.5 21 21" stroke="currentColor" stroke-width="2" fill="none"/>' +
                  '</svg>' +
                '</button>' +
              '</form>' +
              '<div class="auth-area" id="authArea"></div>' +
            '</div>' +
          '</div>' +
        '</div>' +
      '</header>';
  }

  function renderFooter() {
    return '' +
      '<footer class="site-footer"><div class="container footer-grid">' +
        '<div class="footer-col footer-brand">' +
          '<a class="brand brand--footer" href="' + P.index + '">' +
            '<img class="brand-mark" src="/assets/img/logo.jpg" alt="匡">' +
            '<span class="brand-text"><strong>商城</strong><small>SHOP</small></span>' +
          '</a>' +
          '<p>精选小件好物，下单后按订单状态跟进发货；有任何问题可通过留言联系我们。</p>' +
        '</div>' +
      '</div>' +
      '<div class="footer-bottom"><div class="container footer-bottom-inner">' +
        '<span>© 2026 匡·博客 · 用文字与影像记录日常</span>' +
        '<span>赣ICP备2024046162号-1</span>' +
      '</div></div></footer>' +
      '<button class="back-top" id="backTop" type="button" aria-label="回到顶部">↑</button>';
  }

  function updateAuthArea() {
    var box = document.getElementById('authArea');
    if (!box) return;
    if (state.authenticated && state.me) {
      box.innerHTML =
        '<a class="btn btn-ghost" href="' + P.profile + '">' + esc(state.me.username) + '</a>' +
        '<button class="btn btn-primary" type="button" data-mall-logout>退出</button>';
      var btn = box.querySelector('[data-mall-logout]');
      btn.addEventListener('click', function () {
        btn.disabled = true;
        MallAPI.logout().then(function () { global.location.href = P.shop; })
          .catch(function () { btn.disabled = false; });
      });
    } else {
      box.innerHTML =
        '<a class="btn btn-ghost" href="' + authUrl('login', currentPath()) + '">登录</a>' +
        '<a class="btn btn-primary" href="' + authUrl('register', currentPath()) + '">注册</a>';
    }
  }

  function wireChrome() {
    var header = document.getElementById('siteHeader');
    var toggle = document.getElementById('navToggle');
    var panel = document.getElementById('navPanel');
    var backTop = document.getElementById('backTop');

    Array.prototype.forEach.call(document.querySelectorAll('[data-contact-open]'), function (el) {
      el.addEventListener('click', openContactModal);
    });

    document.addEventListener('click', function (event) {
      var btn = event.target.closest('[data-orders-open]');
      if (btn) openOrdersModal();
    });

    if (toggle && panel) {
      toggle.addEventListener('click', function () {
        var open = header.classList.toggle('is-open');
        toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
      });
      document.addEventListener('click', function (event) {
        if (!header.contains(event.target)) {
          header.classList.remove('is-open');
          toggle.setAttribute('aria-expanded', 'false');
        }
      });
      document.addEventListener('keydown', function (event) {
        if (event.key === 'Escape') header.classList.remove('is-open');
      });
    }
    if (backTop) {
      var onScroll = function () {
        if (header) header.classList.toggle('is-scrolled', global.scrollY > 8);
        backTop.classList.toggle('is-visible', global.scrollY > 320);
      };
      global.addEventListener('scroll', onScroll, { passive: true });
      backTop.addEventListener('click', function () {
        global.scrollTo({ top: 0, behavior: 'smooth' });
      });
      onScroll();
    }
  }

  function mountChrome() {
    var headerMount = document.getElementById('headerMount');
    var footerMount = document.getElementById('footerMount');
    if (headerMount) headerMount.outerHTML = renderHeader();
    if (footerMount) footerMount.outerHTML = renderFooter();
    wireChrome();
    updateAuthArea();
  }

  // ---------------------------------------------------------- 表单小工具

  function fieldOf(input) { return input ? input.closest('.field') : null; }

  function clearErrors(form) {
    if (!form) return;
    Array.prototype.forEach.call(form.querySelectorAll('.field-error'), function (n) { n.remove(); });
    var alert = form.querySelector('.form-alert');
    if (alert) alert.remove();
    Array.prototype.forEach.call(form.querySelectorAll('.field-input'), function (n) {
      n.classList.remove('is-error', 'is-ok');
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

  function startCooldown(btn, seconds, label) {
    if (!btn) return;
    var left = Math.max(parseInt(seconds, 10) || 0, 0);
    if (btn.dataset.timer) { clearInterval(parseInt(btn.dataset.timer, 10)); delete btn.dataset.timer; }
    if (!left) { btn.disabled = false; btn.textContent = label; return; }
    btn.disabled = true;
    btn.textContent = left + ' 秒后重发';
    var timer = setInterval(function () {
      left -= 1;
      if (left <= 0) {
        clearInterval(timer); delete btn.dataset.timer;
        btn.disabled = false; btn.textContent = label;
      } else {
        btn.textContent = left + ' 秒后重发';
      }
    }, 1000);
    btn.dataset.timer = String(timer);
  }

  function requireAuth() {
    if (state.authenticated) return true;
    global.location.href = authUrl('login', currentPath());
    return false;
  }

  // ---------------------------------------------------------- 商品卡片

  function productCard(p) {
    var tags = (p.tags && p.tags.length)
      ? '<div class="mall-card-tags">' + p.tags.map(function (t) {
          return '<span class="tag">' + esc(t) + '</span>';
        }).join('') + '</div>' : '';
    return '' +
      '<article class="mall-card">' +
        (p.badge ? '<span class="mall-badge mall-badge--' + esc(p.badge_tone || 'default') + '">' + esc(p.badge) + '</span>' : '') +
        '<a class="mall-card-media" href="' + page('product', 'id=' + p.id) + '" tabindex="-1" aria-hidden="true">' +
          '<img src="' + asset(p.image) + '" alt="' + esc(p.name) + '" loading="lazy"></a>' +
        '<div class="mall-card-body">' +
          '<h3 class="mall-card-title"><a href="' + page('product', 'id=' + p.id) + '">' + esc(p.name) + '</a></h3>' +
          (p.sub_line ? '<p class="mall-card-sub">' + esc(p.sub_line) + '</p>' : '') +
          '<div class="mall-card-meta"><span class="mall-price">' + money(p.price) + '</span>' +
          '<span class="mall-sold">已售 ' + (p.sold || 0) + '</span></div>' +
          tags +
          '<div class="mall-card-actions">' +
            '<button class="btn btn-ghost" type="button" data-add-cart data-pid="' + p.id + '">加入购物车</button>' +
            '<a class="btn btn-primary" href="' + page('product', 'id=' + p.id) + '">查看详情</a>' +
          '</div>' +
        '</div>' +
      '</article>';
  }

  function bindAddCart() {
    var box = root();
    if (!box) return;
    Array.prototype.forEach.call(box.querySelectorAll('[data-add-cart]'), function (btn) {
      btn.addEventListener('click', function () {
        if (!state.authenticated) { global.location.href = page('login', 'next=' + encodeURIComponent(global.location.pathname)); return; }
        var pid = btn.getAttribute('data-pid');
        btn.disabled = true;
        MallAPI.cartAdd({ pid: pid, qty: 1 }).then(function (data) {
          flash(data.message || '已加入购物车。');
          state.cartCount += 1;
          var badge = document.querySelector('[data-cart-badge]');
          if (badge) badge.textContent = state.cartCount;
          btn.disabled = false;
        }).catch(function (err) {
          btn.disabled = false;
          flash(err.message || '加入购物车失败。', true);
        });
      });
    });
  }

  // ---------------------------------------------------------- 页面：商城列表

  function renderShop() {
    mount(UI.loading());
    MallAPI.products().then(function (data) {
      var list = data.products || [];
      if (!list.length) {
        mount(UI.banner('SHOP', '好物精选', '商品正在上架中，稍后再来看看。') + UI.empty('暂无商品', '新的好物正在准备中。'));
        return;
      }
      var shopBanner = '<section class="page-banner">' +
        '<div class="banner-actions">' +
          '<a class="banner-action-link" href="' + P.cart + '">购物车</a>' +
          '<button type="button" class="banner-action-link" data-orders-open>我的订单</button>' +
        '</div>' +
        '<span class="eyebrow">SHOP</span>' +
        '<h1>好物精选</h1>' +
        '<p>挑一件喜欢的小件好物，下单后可在「我的订单」跟进进度。</p>' +
        '</section>';
      mount(shopBanner +
        '<div class="mall-grid">' + list.map(productCard).join('') + '</div>');
      bindAddCart();
    }).catch(function (err) { mount(UI.failure(err)); });
  }

  // ---------------------------------------------------------- 页面：商品详情

  function starsHtml(rating) {
    var full = Math.max(0, Math.min(5, parseInt(rating, 10) || 0));
    var html = '';
    for (var i = 1; i <= 5; i += 1) html += '<span class="pd-star' + (i <= full ? ' is-on' : '') + '">★</span>';
    return html;
  }

  function reviewItem(r) {
    return '' +
      '<li class="pd-review">' +
        '<div class="pd-review-head">' +
          '<img class="pd-review-avatar" src="' + (asset(r.avatar) || '/assets/img/logo.jpg') + '" alt="" loading="lazy">' +
          '<div><strong>' + esc(r.username) + '</strong><div class="pd-review-stars">' + starsHtml(r.rating) + '</div></div>' +
          '<time class="pd-review-time">' + esc(r.created_at || '') + '</time>' +
        '</div>' +
        '<p class="pd-review-body">' + esc(r.content) + '</p>' +
      '</li>';
  }

  function renderProduct() {
    var id = qs('id');
    if (!id) { mount(UI.empty('缺少商品编号', '请从商品列表进入商品详情。')); return; }
    mount(UI.loading());

    MallAPI.product(id).then(function (data) {
      var p = data.product;
      var mainImage = p.image;
      var details = (p.detail_images || []).filter(function (t) { return t.image; });
      var thumbsHtml = details.map(function (t, i) {
        return '<a class="pd-thumb' + (i === 0 ? ' is-active' : '') + '" href="#pd-detail-' + i + '" data-detail-index="' + i + '" data-thumb="' + asset(t.image) + '" data-caption="' + esc(t.caption || '') + '">' +
          '<img src="' + asset(t.image) + '" alt="详情图 ' + (i + 1) + '" loading="lazy"></a>';
      }).join('');
      var detailListHtml = details.map(function (t, i) {
        var cap = t.caption || '';
        return '<div class="pd-detail-item" id="pd-detail-' + i + '" data-detail-index="' + i + '">' +
          (cap ? '<p class="pd-img-caption">' + esc(cap) + '</p>' : '') +
          '<img src="' + asset(t.image) + '" alt="详情图 ' + (i + 1) + '" loading="lazy">' +
        '</div>';
      }).join('');

      var reviewNickname = (state.authenticated && state.me) ? state.me.username : '';
      var reviewFields =
        '<div class="field"><label for="id_nickname">昵称</label>' +
          '<input class="field-input" id="id_nickname" name="nickname" maxlength="50" value="' + esc(reviewNickname) + '" placeholder="填写你的昵称"></div>' +
        '<div class="field"><label for="id_rating">评分</label>' +
          '<select class="field-input" id="id_rating" name="rating">' +
            '<option value="5">5 分 · 非常满意</option><option value="4">4 分 · 满意</option>' +
            '<option value="3">3 分 · 一般</option><option value="2">2 分 · 不满意</option>' +
            '<option value="1">1 分 · 很差</option>' +
          '</select></div>' +
        '<div class="field"><label for="id_content">评价内容</label>' +
          '<textarea class="field-input" id="id_content" name="content" rows="3" placeholder="说说使用感受…"></textarea></div>';

      var reviewsHtml = (p.reviews && p.reviews.length)
        ? '<ul class="pd-review-list">' + p.reviews.map(reviewItem).join('') + '</ul>'
        : UI.empty('暂无评价', '还没有买家评价，期待你的反馈。');

      mount(
        '<section class="pd-head">' +
            (p.badge ? '<span class="mall-badge mall-badge--' + esc(p.badge_tone || 'default') + '">' + esc(p.badge) + '</span>' : '') +
            '<h1 class="pd-title">' + esc(p.name) + '</h1>' +
            (p.intro ? '<p class="pd-intro">' + esc(p.intro) + '</p>' : '') +
        '</section>' +
        '<section class="pd-layout">' +
          '<div class="pd-col-media">' +
            '<div class="pd-main"><img class="pd-main-img" src="' + asset(mainImage) + '" alt="' + esc(p.name) + ' 主图" loading="eager"></div>' +
            (details.length ? '<div class="pd-thumbs">' + thumbsHtml + '</div>' : '') +
          '</div>' +
          '<div class="pd-info">' +
            '<div class="pd-price-row"><span class="mall-price mall-price--lg">' + money(p.price) + '</span>' +
            '<span class="mall-sold">已售 ' + (p.sold || 0) + (p.region ? ' · ' + esc(p.region) : '') + '</span></div>' +
            '<div class="pd-qty"><span>数量</span>' +
              '<button type="button" id="pdMinus" aria-label="减少数量">−</button>' +
              '<input id="pdQty" class="field-input" value="1" inputmode="numeric" maxlength="2">' +
              '<button type="button" id="pdPlus" aria-label="增加数量">＋</button>' +
              (p.sub_line ? '<span class="pd-sub-line">' + esc(p.sub_line) + '</span>' : '') +
            '</div>' +
            '<div class="pd-actions">' +
              '<a class="btn btn-ghost pd-back" href="' + page('shop') + '">返回商城</a>' +
              '<button class="btn btn-ghost" type="button" data-add-cart data-pid="' + p.id + '">加入购物车</button>' +
              '<a class="btn btn-primary" id="pdBuyNow" href="javascript:;">立即购买</a>' +
            '</div>' +
            ((p.tags && p.tags.length) ? '<div class="mall-card-tags">' + p.tags.map(function (t) {
              return '<span class="tag">' + esc(t) + '</span>';
            }).join('') + '</div>' : '') +
          '</div>' +
        '</section>' +
        '<section class="pd-reviews">' +
          '<div class="pd-reviews-head">' +
            '<h2>买家评价 <small>' + (data.avg_rating || 0) + ' 分 · ' + (p.reviews || []).length + ' 条</small></h2>' +
            '<button type="button" class="btn btn-primary" data-review-open>写评价</button>' +
          '</div>' +
          reviewsHtml +
          '<div class="modal" id="reviewModal" hidden>' +
            '<div class="modal-backdrop" data-review-close></div>' +
            '<div class="modal-card" role="dialog" aria-modal="true" aria-labelledby="reviewModalTitle">' +
              '<button type="button" class="modal-close" data-review-close aria-label="关闭">&times;</button>' +
              '<h3 class="modal-title" id="reviewModalTitle">发表评价</h3>' +
              '<form class="pd-review-form" id="reviewForm">' +
                reviewFields +
                '<div class="modal__actions">' +
                  '<button type="button" class="btn btn-ghost" data-review-close>取消</button>' +
                  '<button type="button" class="btn btn-primary" type="submit">提交评价</button>' +
                '</div>' +
              '</form>' +
            '</div>' +
          '</div>' +
        '</section>' +
        (details.length ? '<section class="pd-detail-list">' + detailListHtml + '</section>' : '')
      );

      // 缩略图点击：高亮跟随；定位由原生锚点 #pd-detail-i 完成
      root().addEventListener('click', function (event) {
        var thumb = event.target.closest('[data-thumb]');
        if (!thumb) return;
        var idx = thumb.getAttribute('data-detail-index');
        Array.prototype.forEach.call(root().querySelectorAll('[data-thumb]'), function (t) { t.classList.remove('is-active'); });
        thumb.classList.add('is-active');
      });

      // 数量步进
      var qtyInput = document.getElementById('pdQty');
      function qty() { return Math.max(1, Math.min(99, parseInt(qtyInput.value, 10) || 1)); }
      document.getElementById('pdMinus').addEventListener('click', function () { qtyInput.value = qty() - 1 < 1 ? 1 : qty() - 1; });
      document.getElementById('pdPlus').addEventListener('click', function () { qtyInput.value = Math.min(99, qty() + 1); });

      document.getElementById('pdBuyNow').addEventListener('click', function () {
        if (!state.authenticated) { global.location.href = authUrl('login', currentPath()); return; }
        global.location.href = page('checkout', 'pid=' + p.id + '&qty=' + qty());
      });

      bindAddCart();

      // 右侧信息栏：宽屏下固定上边距 106px；窄屏单列时复位
      var infoEl = document.querySelector('.pd-info');
      function placeInfo() {
        if (!infoEl) return;
        var wide = global.matchMedia('(min-width: 981px)').matches;
        infoEl.style.marginTop = wide ? '106px' : '';
      }
      if (global.__pdPlaceInfo) global.removeEventListener('resize', global.__pdPlaceInfo);
      global.__pdPlaceInfo = placeInfo;
      global.addEventListener('resize', placeInfo);
      placeInfo();

      var reviewModal = document.getElementById('reviewModal');
      var reviewFormEl = document.getElementById('reviewForm');
      function openReviewModal() { reviewModal.hidden = false; }
      function closeReviewModal() { reviewModal.hidden = true; }
      var reviewOpenBtn = root().querySelector('[data-review-open]');
      if (reviewOpenBtn) reviewOpenBtn.addEventListener('click', openReviewModal);
      Array.prototype.forEach.call(root().querySelectorAll('[data-review-close]'), function (el) {
        el.addEventListener('click', closeReviewModal);
      });
      if (reviewFormEl) {
        reviewFormEl.addEventListener('submit', function (event) {
          event.preventDefault();
          clearErrors(reviewFormEl);
          var rating = reviewFormEl.querySelector('#id_rating').value;
          var content = reviewFormEl.querySelector('#id_content').value.trim();
          var nickname = reviewFormEl.querySelector('#id_nickname').value.trim();
          if (!content) { setError(reviewFormEl.querySelector('#id_content'), '请填写评价内容。'); return; }
          var release = markSubmit(reviewFormEl, '提交中…');
          MallAPI.reviewCreate(p.id, { rating: rating, content: content, nickname: nickname }).then(function (res) {
            closeReviewModal();
            flash(res.message || '评价提交成功。');
            renderProduct();
          }).catch(function (err) {
            release();
            showFieldErrors(reviewFormEl, err.errors);
            showAlert(reviewFormEl, err.message || '评价提交失败。');
          });
        });
      }
    }).catch(function (err) { mount(UI.failure(err)); });
  }

  // ---------------------------------------------------------- 页面：购物车

  function cartRow(item) {
    return '' +
      '<div class="cart-row" data-item="' + item.id + '">' +
        '<a class="cart-row-media" href="' + page('product', 'id=' + item.product_id) + '">' +
          '<img src="' + asset(item.image) + '" alt="' + esc(item.name) + '" loading="lazy"></a>' +
        '<div class="cart-row-main">' +
          '<a class="cart-row-name" href="' + page('product', 'id=' + item.product_id) + '">' + esc(item.name) + '</a>' +
          '<span class="mall-price">' + money(item.price) + '</span>' +
        '</div>' +
        '<div class="qty-stepper">' +
          '<button type="button" data-action="minus" data-item="' + item.id + '" aria-label="减少数量">−</button>' +
          '<span>' + item.quantity + '</span>' +
          '<button type="button" data-action="plus" data-item="' + item.id + '" aria-label="增加数量">＋</button>' +
        '</div>' +
        '<div class="cart-row-sub">' + money(item.subtotal) + '</div>' +
        '<button class="cart-row-remove" type="button" data-remove data-item="' + item.id + '">删除</button>' +
      '</div>';
  }

  function renderCart() {
    if (!requireAuth()) return;
    mount(UI.loading());

    function load() {
      MallAPI.cart().then(function (data) {
        var items = data.items || [];
      if (!items.length) {
        mount(UI.banner('CART', '购物车', '购物车还是空的。') +
          UI.empty('购物车为空', '去逛逛，挑一件喜欢的好物吧。') +
          '<div class="mall-empty-actions"><a class="btn btn-primary" href="' + P.shop + '">去逛逛</a></div>');
        return;
      }
      mount(
        UI.banner('CART', '购物车', '确认商品数量后进入结算。') +
        '<div class="cart-panel">' + items.map(cartRow).join('') +
          '<div class="cart-footer"><div class="cart-total">合计：<strong>' + money(data.total) + '</strong></div>' +
          '<a class="btn btn-primary" href="' + page('checkout', 'source=cart') + '">去结算</a></div>' +
        '</div>'
      );
      bindCart();
      }).catch(function (err) { mount(UI.failure(err)); });
    }

    function bindCart() {
      var box = root();
      Array.prototype.forEach.call(box.querySelectorAll('[data-action]'), function (btn) {
        btn.addEventListener('click', function () {
          MallAPI.cartUpdate({ item_id: btn.getAttribute('data-item'), action: btn.getAttribute('data-action') })
            .then(load).catch(function (err) { flash(err.message || '操作失败。', true); });
        });
      });
      Array.prototype.forEach.call(box.querySelectorAll('[data-remove]'), function (btn) {
        btn.addEventListener('click', function () {
          MallAPI.cartRemove({ item_id: btn.getAttribute('data-item') })
            .then(load).catch(function (err) { flash(err.message || '删除失败。', true); });
        });
      });
    }

    load();
  }

  // ---------------------------------------------------------- 页面：结算

  var PAY_DESC = {
    wechat_qr: '提交订单后展示收款码，用微信扫一扫付款',
    alipay_qr: '提交订单后展示收款码，用支付宝扫一扫付款'
  };

  // 商品清单（与确认订单截图一致：图片 / 名称 / 单价×数量 / 小计）
  function checkoutItems(source, preview) {
    if (source === 'cart' && preview) {
      return (preview.items || []).map(function (i) {
        return checkoutItem(i.image, i.name, i.price, i.quantity, i.subtotal);
      }).join('');
    }
    if (source === 'single' && preview) {
      var qty = parseInt(qs('qty'), 10) || 1;
      var sub = (Number(preview.price) * qty).toFixed(2);
      return checkoutItem(preview.image, preview.name, preview.price, qty, sub);
    }
    return '<p class="checkout-rebuy-tip">再次购买：商品清单与金额以提交订单时的快照为准。</p>';
  }

  function checkoutItem(image, name, price, qty, subtotal) {
    var media = image
      ? '<img src="' + asset(image) + '" alt="' + esc(name) + '">'
      : '<div class="media-placeholder">暂无图片</div>';
    return '<div class="order-item">' +
      '<div class="order-item__media">' + media + '</div>' +
      '<div class="order-item__info">' +
        '<div class="order-item__name">' + esc(name) + '</div>' +
        '<div class="order-item__price">¥' + Number(price || 0).toFixed(2) + ' × ' + qty + '</div>' +
      '</div>' +
      '<div class="order-item__subtotal">¥' + Number(subtotal || 0).toFixed(2) + '</div>' +
    '</div>';
  }

  function checkoutTotal(source, preview) {
    if (source === 'cart' && preview) return preview.total;
    if (source === 'single' && preview) return (Number(preview.price) * (parseInt(qs('qty'), 10) || 1)).toFixed(2);
    return 0;
  }

  function renderCheckout() {
    if (!requireAuth()) return;
    var source = qs('source') || (qs('pid') ? 'single' : 'cart');
    mount(UI.loading());

    var previewPromise = source === 'cart' ? MallAPI.cart()
      : source === 'single' ? MallAPI.product(qs('id') || qs('pid')).then(function (d) { return d.product; })
      : Promise.resolve(null);

    Promise.all([MallAPI.addresses(), MallAPI.payMethods(), previewPromise]).then(function (results) {
      var addresses = results[0].addresses || [];
      var payMethods = results[1].pay_methods || [];
      var preview = results[2];

      var addrOptions = addresses.map(function (a) {
        return '<label class="addr-option' + (a.is_default ? ' is-default' : '') + '">' +
          '<input type="radio" name="address_id" value="' + a.id + '"' + (a.is_default ? ' checked' : '') + '>' +
          '<span class="addr-option__body">' +
            '<span class="addr-option__name">' + esc(a.recipient_name) +
              '<span class="addr-option__phone">' + esc(a.recipient_phone) + '</span>' +
              '<span class="addr-option__addr">' + esc(a.full_address) + '</span>' +
            '</span>' +
            (a.is_default ? '<span class="addr-badge">默认地址</span>' : '') +
          '</span></label>';
      }).join('');

      var newAddrFields = '' +
        '<div class="field-row two-col">' +
          '<div class="field"><label for="id_recipient_name">收货人</label>' +
            '<input class="field-input" id="id_recipient_name" name="recipient_name" placeholder="姓名"></div>' +
          '<div class="field"><label for="id_recipient_phone">手机号</label>' +
            '<input class="field-input" id="id_recipient_phone" name="recipient_phone" placeholder="11 位手机号" inputmode="numeric"></div>' +
        '</div>' +
        '<div class="field-row three-col">' + regionSelectsHtml() + '</div>' +
        '<div class="field"><label for="id_detail_address">详细地址</label>' +
          '<input class="field-input" id="id_detail_address" name="detail_address" placeholder="街道、门牌号等"></div>' +
        '<label class="check-label"><input class="field-check" type="checkbox" name="set_default" value="on">设为默认地址</label>';

      var payOptions = payMethods.map(function (m, index) {
        var icon = m.code === 'wechat_qr' ? '微' : m.code === 'alipay_qr' ? '支' : (m.label || '').charAt(0);
        return '<label class="pay-option' + (index === 0 ? ' is-active' : '') + '">' +
          '<input type="radio" name="pay_method" value="' + esc(m.code) + '"' + (index === 0 ? ' checked' : '') + '>' +
          '<span class="pay-option__icon">' + esc(icon) + '</span>' +
          '<span class="pay-option__body">' +
            '<span class="pay-option__name">' + esc(m.label) + '</span>' +
            '<span class="pay-option__desc">' + esc(PAY_DESC[m.code] || '') + '</span>' +
          '</span>' +
        '</label>';
      }).join('');

      mount(
        '<h1 class="checkout-title">确认订单</h1>' +
        '<div class="checkout-layout">' +
          '<section class="checkout-card checkout-items">' +
            '<h2 class="checkout-card__title">商品清单</h2>' +
            '<div class="checkout-item-list">' + checkoutItems(source, preview) + '</div>' +
          '</section>' +
          '<form id="checkoutForm" class="checkout-form">' +
            '<section class="checkout-card">' +
              '<h2 class="checkout-card__title">收货信息</h2>' +
              (addrOptions ? '<div class="addr-options">' + addrOptions + '</div>' : '') +
              '<div class="addr-entry">' +
                '<button type="button" class="btn-link" id="toggleNewAddr">' + (addresses.length ? '填写新收货地址' : '填写收货地址') + '</button>' +
                '<span class="addr-entry__summary" id="addrEntrySummary" hidden></span>' +
              '</div>' +
              '<label class="form-field remark-field">' +
                '<span>备注（选填）</span>' +
                '<textarea class="field-input" id="id_remark" name="remark" rows="2" placeholder="对订单的补充说明"></textarea>' +
              '</label>' +
            '</section>' +
            '<section class="checkout-card">' +
              '<h2 class="checkout-card__title">支付方式</h2>' +
              '<div class="pay-list">' + payOptions + '</div>' +
            '</section>' +
            '<div class="checkout-bar">' +
              '<div class="checkout-total">应付总额：<strong>¥' + Number(checkoutTotal(source, preview)).toFixed(2) + '</strong></div>' +
              '<button type="submit" class="btn btn-primary btn-buy">提交订单</button>' +
            '</div>' +
          '</form>' +
          '<div class="modal" id="checkoutAddrModal" hidden>' +
            '<div class="modal-backdrop" data-checkout-addr-close></div>' +
            '<div class="modal-card" role="dialog" aria-modal="true" aria-labelledby="checkoutAddrTitle">' +
              '<button type="button" class="modal-close" data-checkout-addr-close aria-label="关闭">&times;</button>' +
              '<h3 class="modal-title" id="checkoutAddrTitle">收货地址</h3>' +
              '<div class="addr-form" id="checkoutAddrForm">' + newAddrFields + '</div>' +
              '<div class="modal__actions">' +
                '<button type="button" class="btn btn-ghost" data-checkout-addr-close>取消</button>' +
                '<button type="button" class="btn btn-primary" id="checkoutAddrConfirm">确认地址</button>' +
              '</div>' +
            '</div>' +
          '</div>' +
        '</div>'
      );

      var addrModal = document.getElementById('checkoutAddrModal');
      var summary = document.getElementById('addrEntrySummary');
      var toggleBtn = document.getElementById('toggleNewAddr');
      var confirmBtn = document.getElementById('checkoutAddrConfirm');
      var useNewAddr = false;
      bindRegionSelects(root());

      function addrField(id) { var el = document.getElementById(id); return el ? el.value.trim() : ''; }
      function closeAddrModal() { addrModal.hidden = true; }
      function openAddrModal() {
        addrModal.hidden = false;
        var radios = root().querySelectorAll('input[name=address_id]');
        Array.prototype.forEach.call(radios, function (r) { r.checked = false; });
      }
      function addrSummary() {
        var name = addrField('id_recipient_name');
        var phone = addrField('id_recipient_phone');
        var region = ['id_province', 'id_city', 'id_district', 'id_detail_address']
          .map(addrField).filter(Boolean).join(' ');
        return (name ? name + ' ' : '') + (phone ? phone + ' ' : '') + region;
      }

      toggleBtn.addEventListener('click', openAddrModal);
      confirmBtn.addEventListener('click', function () {
        useNewAddr = true;
        var text = addrSummary();
        if (text) { summary.textContent = text; summary.hidden = false; }
        closeAddrModal();
      });
      Array.prototype.forEach.call(root().querySelectorAll('[data-checkout-addr-close]'), function (el) {
        el.addEventListener('click', function () {
          closeAddrModal();
          if (!useNewAddr) {
            var radios = root().querySelectorAll('input[name=address_id]');
            if (radios.length && !root().querySelector('input[name=address_id]:checked')) radios[0].checked = true;
          }
        });
      });

      var payLabels = root().querySelectorAll('.pay-option');
      Array.prototype.forEach.call(payLabels, function (label) {
        label.addEventListener('change', function () {
          Array.prototype.forEach.call(payLabels, function (l) { l.classList.remove('is-active'); });
          label.classList.add('is-active');
        });
      });

      var form = document.getElementById('checkoutForm');
      form.addEventListener('submit', function (event) {
        event.preventDefault();
        clearErrors(form);

        var payload = { source: source };
        if (source === 'single') { payload.pid = qs('pid'); payload.qty = qs('qty') || '1'; }

        var chosen = root().querySelector('input[name=address_id]:checked');
        if (chosen && !useNewAddr) {
          payload.address_id = chosen.value;
        } else {
          ['recipient_name', 'recipient_phone', 'province', 'city', 'district', 'detail_address'].forEach(function (f) {
            var input = document.getElementById('id_' + f);
            payload[f] = input ? input.value.trim() : '';
          });
          payload.set_default = root().querySelector('input[name=set_default]').checked ? 'on' : '';
        }

        var payRadio = root().querySelector('input[name=pay_method]:checked');
        payload.pay_method = payRadio ? payRadio.value : '';
        payload.remark = document.getElementById('id_remark').value.trim();

        var release = markSubmit(form, '提交中…');
        MallAPI.orderCreate(payload).then(function (data) {
          mount(
            '<div class="empty-state order-success"><h3>订单已提交</h3>' +
            '<p>订单号：' + esc(data.order_no) + '</p>' +
            '<div class="mall-empty-actions">' +
              '<a class="btn btn-primary" href="' + P.profile + '">查看我的订单</a>' +
              '<a class="btn btn-ghost" href="' + P.shop + '">继续逛逛</a>' +
            '</div></div>'
          );
        }).catch(function (err) {
          release();
          showFieldErrors(form, err.errors);
          // 新地址校验失败时重新打开地址弹窗，便于在弹窗内修正
          var addrFields = ['recipient_name', 'recipient_phone', 'province', 'city', 'district', 'detail_address'];
          if (useNewAddr && err.errors && Object.keys(err.errors).some(function (k) {
            return addrFields.indexOf(k) >= 0;
          })) {
            addrModal.hidden = false;
          }
          showAlert(form, err.message || '提交订单失败，请检查填写内容。');
        });
      });
    }).catch(function (err) { mount(UI.failure(err)); });
  }

  // ---------------------------------------------------------- 页面：我的订单

  var STATUS_TONE = { pending: 'pending', paid: 'paid', shipped: 'shipped', done: 'done', cancelled: 'cancelled' };

  function maskPhone(phone) {
    phone = String(phone || '');
    if (phone.length >= 7) return phone.slice(0, 3) + '****' + phone.slice(-4);
    return phone;
  }

  function orderItemMedia(i) {
    return i.image
      ? '<img src="' + asset(i.image) + '" alt="' + esc(i.product_name) + '" loading="lazy">'
      : '<span class="media-placeholder">暂无图片</span>';
  }

  function orderItemRow(i) {
    return '<div class="order-item">' +
      '<div class="order-item__media">' + orderItemMedia(i) + '</div>' +
      '<div class="order-item__info">' +
        '<span class="order-item__name">' + esc(i.product_name) + '</span>' +
        '<span class="order-item__price">× ' + i.quantity + '</span>' +
      '</div>' +
    '</div>';
  }

  function orderCard(order) {
    return '' +
      '<article class="order-card order-card--clickable" data-detail-no="' + esc(order.order_no) + '" tabindex="0" role="button" aria-label="查看订单 ' + esc(order.order_no) + '">' +
        '<header class="order-card-head">' +
          '<span class="order-no">订单号：' + esc(order.order_no) + '</span>' +
          '<span class="order-status order-status--' + (STATUS_TONE[order.status] || 'pending') + '">' + esc(order.status_label) + '</span>' +
        '</header>' +
        '<div class="order-items">' + order.items.map(orderItemRow).join('') + '</div>' +
        '<footer class="order-card-foot">' +
          '<span class="order-time">下单时间：' + esc(order.created_at) + '</span>' +
          '<div class="order-card-right"><span class="order-total">' + money(order.total_amount) + '</span></div>' +
        '</footer>' +
      '</article>';
  }

  function orderTimeline(order) {
    var nodes = [];
    if (order.created_at && ['paid', 'shipped', 'done'].indexOf(order.status) !== -1) {
      nodes.push({ cls: '', label: '已下单', time: order.created_at });
    }
    if (order.admin_seen_at) {
      nodes.push({ cls: '', label: '已收到订单', time: order.admin_seen_at });
    }
    if (order.shipped_at || order.carrier_label || order.tracking_no) {
      nodes.push({ cls: '', label: '已发货', ship: [order.carrier_label, order.tracking_no].filter(Boolean).join('  ') });
    }
    if (order.completed_at) {
      nodes.push({ cls: 'tl-item--done', label: '已完成', time: order.completed_at });
    }
    if (!nodes.length) return '';
    return '<div class="order-timeline">' + nodes.map(function (n) {
      var body = '<span class="tl-label' + (n.cls ? ' ship-tag--done' : ' ship-tag') + '">' + esc(n.label) + '</span>' +
        (n.ship ? '<span class="tl-ship">' + esc(n.ship) + '</span>' : '') +
        (n.time ? '<span class="tl-time">' + esc(n.time) + '</span>' : '');
      return '<div class="tl-item ' + n.cls + '"><span class="tl-dot"></span><div class="tl-body">' + body + '</div></div>';
    }).join('') + '</div>';
  }

  function orderDetailModal() {
    return '' +
      '<div class="modal" id="orderDetailModal" hidden>' +
        '<div class="modal-backdrop" data-order-close></div>' +
        '<div class="modal-card" role="dialog" aria-modal="true" aria-labelledby="orderDetailTitle">' +
          '<button type="button" class="modal-close" data-order-close aria-label="关闭">&times;</button>' +
          '<h3 class="modal-title" id="orderDetailTitle">订单详情</h3>' +
          '<div class="detail-order-no"><span class="detail-label">订单号：</span><span id="detailOrderNo"></span></div>' +
          '<div class="detail-items" id="detailItems"></div>' +
          '<div id="detailTimeline"></div>' +
          '<div id="detailAddr"></div>' +
          '<div class="detail-actions" id="detailActions"></div>' +
        '</div>' +
      '</div>';
  }

  function renderOrders() {
    if (!requireAuth()) return;
    mount(UI.loading());

    var orders = [];

    function findOrder(no) {
      return orders.filter(function (o) { return o.order_no === no; })[0];
    }

    function closeModal() {
      var m = document.getElementById('orderDetailModal');
      if (m) m.hidden = true;
    }

    function renderActions(order) {
      var html = '';
      if (order.actions.can_rebuy) html += '<button class="btn btn-primary" type="button" data-action="rebuy" data-no="' + esc(order.order_no) + '">再次购买</button>';
      if (order.actions.can_confirm) html += '<button class="btn btn-primary" type="button" data-action="confirm" data-no="' + esc(order.order_no) + '">确认收货</button>';
      if (order.actions.can_cancel) html += '<button class="btn btn-danger" type="button" data-action="cancel" data-no="' + esc(order.order_no) + '">取消订单</button>';
      if (order.actions.can_delete) html += '<button class="btn btn-danger" type="button" data-action="delete" data-no="' + esc(order.order_no) + '">删除订单</button>';
      return html;
    }

    function openModal(order) {
      var addr = '';
      if (order.recipient_name || order.recipient_address) {
        addr = '<div class="detail-addr">' +
          '<span class="addr-badge">收</span>' +
          '<span class="detail-addr-name">' + esc(order.recipient_name) + '</span>' +
          '<span class="detail-addr-sep">，</span>' +
          '<span class="detail-addr-phone">' + esc(maskPhone(order.recipient_phone)) + '</span>' +
          '<span class="detail-addr-sep">，</span>' +
          '<span class="detail-addr-address">' + esc(order.recipient_address) + '</span>' +
        '</div>';
      }
      if (order.remark) {
        addr += '<div class="detail-remark"><span class="detail-label">订单备注：</span>' + esc(order.remark) + '</div>';
      }

      document.getElementById('detailOrderNo').textContent = order.order_no;
      document.getElementById('detailItems').innerHTML = (order.items || []).map(orderItemRow).join('');
      document.getElementById('detailTimeline').innerHTML = orderTimeline(order);
      document.getElementById('detailAddr').innerHTML = addr;
      document.getElementById('detailActions').innerHTML = renderActions(order);
      document.getElementById('orderDetailModal').hidden = false;
      bindModalActions();
    }

    function bindModalActions() {
      var box = document.getElementById('detailActions');
      if (!box) return;
      Array.prototype.forEach.call(box.querySelectorAll('[data-action]'), function (btn) {
        btn.addEventListener('click', function () {
          var action = btn.getAttribute('data-action');
          var no = btn.getAttribute('data-no');
          if (action === 'rebuy') {
            MallAPI.orderRepurchase(no).then(function () {
              global.location.href = page('checkout', 'source=repurchase');
            }).catch(function (err) { flash(err.message || '操作失败。', true); });
            return;
          }
          var confirmText = action === 'delete' ? '确定删除这条订单记录吗？' : '确定执行该操作吗？';
          if (!global.confirm(confirmText)) return;
          var req = action === 'confirm' ? MallAPI.orderConfirm(no)
            : action === 'cancel' ? MallAPI.orderCancel(no)
            : MallAPI.orderDelete(no);
          req.then(function (res) { flash(res.message || '操作成功。'); closeModal(); load(); })
            .catch(function (err) { flash(err.message || '操作失败。', true); });
        });
      });
    }

    function bindOrders() {
      var box = root();
      Array.prototype.forEach.call(box.querySelectorAll('[data-detail-no]'), function (card) {
        var open = function () {
          var order = findOrder(card.getAttribute('data-detail-no'));
          if (order) openModal(order);
        };
        card.addEventListener('click', open);
        card.addEventListener('keydown', function (e) {
          if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); open(); }
        });
      });
      Array.prototype.forEach.call(box.querySelectorAll('[data-order-close]'), function (el) {
        el.addEventListener('click', closeModal);
      });
    }

    function load() {
      MallAPI.orders().then(function (data) {
        orders = data.orders || [];
        if (!orders.length) {
          mount('<section class="orders-panel"><h2 class="orders-panel__title">我的订单</h2>' +
            UI.empty('暂无订单', '去逛逛，看看有什么喜欢的好物。') +
            '<div class="mall-empty-actions"><a class="btn btn-primary" href="' + P.shop + '">去逛逛</a></div></section>');
          return;
        }
        mount('<section class="orders-panel"><h2 class="orders-panel__title">我的订单</h2>' +
          '<div class="order-list">' + orders.map(orderCard).join('') + '</div></section>' + orderDetailModal());
        bindOrders();
      }).catch(function (err) { mount(UI.failure(err)); });
    }

    load();
  }

  // ---------------------------------------------------------- 页面：账户 / 地址簿

  function avatarInitial(name) {
    return (name || '?').charAt(0).toUpperCase();
  }

  function addressCard(a) {
    return '' +
      '<div class="addr-card' + (a.is_default ? ' is-default' : '') + '" data-addr="' + a.id + '">' +
        '<div class="addr-card-main">' +
          '<span class="addr-avatar" aria-hidden="true">' + esc(avatarInitial(a.recipient_name)) + '</span>' +
          '<div class="addr-card-top"><strong>' + esc(a.recipient_name) + '</strong>' +
          '<span class="addr-card-phone">' + esc(a.recipient_phone) + '</span></div>' +
          '<p class="addr-card-detail">' + esc(a.full_address) + '</p>' +
        '</div>' +
        '<div class="addr-card-actions">' +
          '<button type="button" class="btn-link" data-addr-edit data-addr="' + a.id + '">编辑</button>' +
          (a.is_default ? '' : '<button type="button" class="btn-link" data-addr-default data-addr="' + a.id + '">设默认</button>') +
          '<button type="button" class="btn-link btn-link--danger" data-addr-delete data-addr="' + a.id + '">删除</button>' +
        '</div>' +
      '</div>';
  }

  function addressModal() {
    return '' +
      '<div class="modal" id="addrModal" hidden>' +
        '<div class="modal-backdrop" data-modal-close></div>' +
        '<div class="modal-card" role="dialog" aria-modal="true" aria-labelledby="addrModalTitle">' +
          '<button type="button" class="modal-close" data-modal-close aria-label="关闭">&times;</button>' +
          '<h3 class="modal-title" id="addrModalTitle">添加地址</h3>' +
          '<form class="addr-form" id="addrForm">' +
            '<input type="hidden" id="id_addr_id" name="addr_id">' +
            '<div class="field-row two-col">' +
              '<div class="field"><label for="id_recipient_name">收货人</label>' +
                '<input class="field-input" id="id_recipient_name" name="recipient_name" placeholder="姓名"></div>' +
              '<div class="field"><label for="id_recipient_phone">手机号</label>' +
                '<input class="field-input" id="id_recipient_phone" name="recipient_phone" placeholder="11 位手机号" inputmode="numeric"></div>' +
            '</div>' +
            '<div class="field-row three-col">' + regionSelectsHtml() + '</div>' +
            '<div class="field"><label for="id_detail_address">详细地址</label>' +
              '<input class="field-input" id="id_detail_address" name="detail_address" placeholder="街道、门牌号等"></div>' +
            '<label class="check-label"><input class="field-check" type="checkbox" name="set_default" value="on">设为默认地址</label>' +
            '<div class="info-actions"><button class="btn btn-primary" type="submit">保存地址</button></div>' +
          '</form>' +
        '</div>' +
      '</div>';
  }

  function renderAccount() {
    if (!requireAuth()) return;
    mount(UI.loading());

    function load() {
      Promise.all([MallAPI.me(), MallAPI.addresses()]).then(function (results) {
        var me = results[0].customer || state.me || {};
        var addresses = results[1].addresses || [];
        state.me = me;

        mount(
          '<div class="account-wrap">' +
            '<nav class="account-tabs" role="tablist" aria-label="账户中心">' +
              '<button type="button" class="account-tab is-active" data-tab="info">账号管理</button>' +
              '<button type="button" class="account-tab" data-tab="profile">个人资料</button>' +
              '<button type="button" class="account-tab" data-tab="address">收货地址</button>' +
              '<button type="button" class="account-tab" data-tab="password">修改密码</button>' +
            '</nav>' +

            '<section class="account-panel" data-panel="info">' +
              '<div class="account-card">' +
                '<h2 class="account-card-title">您的基础信息</h2>' +
                '<div class="center-avatar-lg">' + esc(avatarInitial(me.username)) + '</div>' +
                '<form id="infoForm" class="info-form">' +
                  '<div class="info-row"><span class="info-label">账号名</span>' +
                    '<span class="info-value">' + esc(me.username) + '</span></div>' +
                  '<label class="info-row"><span class="info-label">登录邮箱</span>' +
                    '<input class="field-input" type="email" id="id_email" name="email" value="' + esc(me.email || '') + '" placeholder="选填"></label>' +
                  '<div class="info-actions"><button class="btn btn-primary" type="submit">保存资料</button></div>' +
                '</form>' +
              '</div>' +
            '</section>' +

            '<section class="account-panel" data-panel="profile" hidden>' +
              '<div class="account-card">' +
                '<h2 class="account-card-title">个人资料</h2>' +
                '<div class="center-avatar-lg">' + esc(avatarInitial(me.username)) + '</div>' +
                '<form id="phoneForm" class="info-form">' +
                  '<div class="info-row"><span class="info-label">账号名</span>' +
                    '<span class="info-value">' + esc(me.username) + '</span></div>' +
                  '<label class="info-row"><span class="info-label">手机号</span>' +
                    '<input class="field-input" type="tel" id="id_phone" name="phone" value="' + esc(me.phone || '') + '" placeholder="选填，11 位手机号" inputmode="numeric"></label>' +
                  '<div class="info-actions"><button class="btn btn-primary" type="submit">保存资料</button></div>' +
                '</form>' +
              '</div>' +
            '</section>' +

            '<section class="account-panel" data-panel="address" hidden>' +
              '<div class="account-card">' +
                '<div class="addr-section-head"><h2 class="account-card-title">收货地址</h2>' +
                  '<button type="button" class="btn-link" data-addr-add>添加地址</button></div>' +
                '<div class="addr-card-list">' + (addresses.length ? addresses.map(addressCard).join('') : '') + '</div>' +
                (addresses.length ? '' : '<p class="empty-text">还没有收货地址，点击右上角「添加地址」新增。</p>') +
              '</div>' +
            '</section>' +

            '<section class="account-panel" data-panel="password" hidden>' +
              '<div class="account-card">' +
                '<h2 class="account-card-title">修改密码</h2>' +
                '<form id="pwdForm" class="info-form">' +
                  '<div class="field"><label for="id_password_old">原密码</label>' +
                    '<input class="field-input" type="password" id="id_password_old" name="password_old" autocomplete="current-password"></div>' +
                  '<div class="field"><label for="id_password_new">新密码</label>' +
                    '<input class="field-input" type="password" id="id_password_new" name="password_new" autocomplete="new-password"></div>' +
                  '<div class="field"><label for="id_password_confirm">确认新密码</label>' +
                    '<input class="field-input" type="password" id="id_password_confirm" name="password_confirm" autocomplete="new-password"></div>' +
                  '<div class="field"><label for="id_email_code">邮箱验证码</label>' +
                    '<div class="email-row"><input class="field-input" type="text" id="id_email_code" name="email_code" placeholder="6 位数字" inputmode="numeric" maxlength="6" autocomplete="off">' +
                    '<button class="code-btn" type="button" id="pwdEmailCode" data-cooldown="60" data-label="获取验证码">获取验证码</button></div>' +
                    '<p class="field-hint">验证码将发送至当前账号绑定的邮箱。</p></div>' +
                  '<div class="info-actions"><button class="btn btn-primary" type="submit">保存修改</button></div>' +
                '</form>' +
              '</div>' +
            '</section>' +

            addressModal() +
          '</div>'
        );

        bindTabs();
        bindProfile(me);
        bindAddresses(addresses, load);
        bindPassword();
      }).catch(function (err) { mount(UI.failure(err)); });
    }

    function bindTabs() {
      var box = root();
      Array.prototype.forEach.call(box.querySelectorAll('.account-tab'), function (btn) {
        btn.addEventListener('click', function () {
          var key = btn.getAttribute('data-tab');
          Array.prototype.forEach.call(box.querySelectorAll('.account-tab'), function (b) {
            b.classList.toggle('is-active', b === btn);
          });
          Array.prototype.forEach.call(box.querySelectorAll('.account-panel'), function (panel) {
            panel.hidden = panel.getAttribute('data-panel') !== key;
          });
        });
      });
    }

    function bindProfile(me) {
      var infoForm = document.getElementById('infoForm');
      infoForm.addEventListener('submit', function (event) {
        event.preventDefault();
        clearErrors(infoForm);
        var payload = { email: infoForm.querySelector('#id_email').value.trim(), phone: me.phone || '' };
        var release = markSubmit(infoForm, '保存中…');
        MallAPI.profileSave(payload).then(function (res) {
          me.email = payload.email;
          state.me = me;
          flash(res.message || '基础信息已保存。');
          release();
        }).catch(function (err) {
          release();
          showFieldErrors(infoForm, err.errors);
          showAlert(infoForm, err.message || '保存失败，请检查填写内容。');
        });
      });

      var phoneForm = document.getElementById('phoneForm');
      phoneForm.addEventListener('submit', function (event) {
        event.preventDefault();
        clearErrors(phoneForm);
        var payload = { email: me.email || '', phone: phoneForm.querySelector('#id_phone').value.trim() };
        var release = markSubmit(phoneForm, '保存中…');
        MallAPI.profileSave(payload).then(function (res) {
          me.phone = payload.phone;
          state.me = me;
          flash(res.message || '基础信息已保存。');
          release();
        }).catch(function (err) {
          release();
          showFieldErrors(phoneForm, err.errors);
          showAlert(phoneForm, err.message || '保存失败，请检查填写内容。');
        });
      });
    }

    function bindPassword() {
      var form = document.getElementById('pwdForm');
      var codeBtn = document.getElementById('pwdEmailCode');
      codeBtn.addEventListener('click', function () {
        if (codeBtn.disabled) return;
        codeBtn.disabled = true;
        codeBtn.textContent = '发送中…';
        MallAPI.emailCode({ purpose: 'change' }).then(function (res) {
          flash(res.message || '验证码已发送。');
          startCooldown(codeBtn, 60, codeBtn.getAttribute('data-label'));
        }).catch(function (err) {
          flash(err.message || '发送失败，请稍后重试。', true);
          startCooldown(codeBtn, (err.data && err.data.cooldown) || 0, codeBtn.getAttribute('data-label'));
        });
      });

      form.addEventListener('submit', function (event) {
        event.preventDefault();
        clearErrors(form);
        var payload = {
          password_old: form.querySelector('#id_password_old').value,
          password_new: form.querySelector('#id_password_new').value,
          password_confirm: form.querySelector('#id_password_confirm').value,
          email_code: form.querySelector('#id_email_code').value.trim()
        };
        var release = markSubmit(form, '提交中…');
        MallAPI.passwordChange(payload).then(function (res) {
          flash(res.message || '密码修改成功。');
          form.reset();
          release();
        }).catch(function (err) {
          release();
          showFieldErrors(form, err.errors);
          showAlert(form, err.message || '修改密码失败，请检查填写内容。');
        });
      });
    }

    function bindAddresses(addresses, reload) {
      var box = root();
      var modal = document.getElementById('addrModal');
      var form = document.getElementById('addrForm');

      function openModal(a) {
        modal.hidden = false;
        document.getElementById('addrModalTitle').textContent = a ? '编辑地址' : '添加地址';
        document.getElementById('id_addr_id').value = a ? a.id : '';
        document.getElementById('id_recipient_name').value = a ? a.recipient_name : '';
        document.getElementById('id_recipient_phone').value = a ? a.recipient_phone : '';
        bindRegionSelects(modal, a ? { province: a.province, city: a.city, district: a.district } : null);
        document.getElementById('id_detail_address').value = a ? a.detail_address : '';
        form.querySelector('input[name=set_default]').checked = !!(a && a.is_default);
      }
      function closeModal() { modal.hidden = true; }

      Array.prototype.forEach.call(box.querySelectorAll('[data-modal-close]'), function (el) {
        el.addEventListener('click', closeModal);
      });

      var addBtn = box.querySelector('[data-addr-add]');
      if (addBtn) addBtn.addEventListener('click', function () { openModal(null); });

      Array.prototype.forEach.call(box.querySelectorAll('[data-addr-edit]'), function (btn) {
        btn.addEventListener('click', function () {
          var a = addresses.filter(function (x) { return String(x.id) === btn.getAttribute('data-addr'); })[0];
          if (a) openModal(a);
        });
      });
      Array.prototype.forEach.call(box.querySelectorAll('[data-addr-default]'), function (btn) {
        btn.addEventListener('click', function () {
          MallAPI.addressDefault(btn.getAttribute('data-addr')).then(reload)
            .catch(function (err) { flash(err.message || '操作失败。', true); });
        });
      });
      Array.prototype.forEach.call(box.querySelectorAll('[data-addr-delete]'), function (btn) {
        btn.addEventListener('click', function () {
          if (!global.confirm('确定删除该收货地址吗？')) return;
          MallAPI.addressDelete(btn.getAttribute('data-addr')).then(reload)
            .catch(function (err) { flash(err.message || '删除失败。', true); });
        });
      });

      form.addEventListener('submit', function (event) {
        event.preventDefault();
        clearErrors(form);
        var payload = {
          addr_id: document.getElementById('id_addr_id').value,
          recipient_name: document.getElementById('id_recipient_name').value.trim(),
          recipient_phone: document.getElementById('id_recipient_phone').value.trim(),
          province: document.getElementById('id_province').value.trim(),
          city: document.getElementById('id_city').value.trim(),
          district: document.getElementById('id_district').value.trim(),
          detail_address: document.getElementById('id_detail_address').value.trim(),
          set_default: form.querySelector('input[name=set_default]').checked ? 'on' : ''
        };
        var release = markSubmit(form, '保存中…');
        MallAPI.addressSave(payload).then(function () {
          flash('地址已保存。');
          closeModal();
          reload();
        }).catch(function (err) {
          release();
          showFieldErrors(form, err.errors);
          showAlert(form, err.message || '保存失败，请检查填写内容。');
        });
      });
    }

    load();
  }

  // ---------------------------------------------------------- 页面：留言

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

  // ---------------------------------------------------------- 联系我们弹窗（全局，非独立页面）

  var contactModalEl = null;
  var contactEscHandler = null;

  function closeContactModal() {
    if (contactModalEl) { contactModalEl.remove(); contactModalEl = null; }
    if (contactEscHandler) { document.removeEventListener('keydown', contactEscHandler); contactEscHandler = null; }
  }

  function loadContactThreads(threadsBox) {
    MallAPI.contactThreads().then(function (data) {
      var threads = data.threads || [];
      threadsBox.innerHTML = threads.length
        ? '<div class="contact-thread-list">' + threads.map(threadItem).join('') + '</div>' : '';
    }).catch(function () { threadsBox.innerHTML = ''; });
  }

  function openContactModal() {
    closeContactModal();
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
    contactModalEl = overlay;

    loadContactThreads(overlay.querySelector('#contactThreads'));

    Array.prototype.forEach.call(overlay.querySelectorAll('[data-contact-close]'), function (el) {
      el.addEventListener('click', closeContactModal);
    });
    contactEscHandler = function (event) { if (event.key === 'Escape') closeContactModal(); };
    document.addEventListener('keydown', contactEscHandler);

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
      var release = markSubmit(form, '提交中…');
      MallAPI.contactSubmit(payload).then(function (res) {
        flash(res.message || '留言已提交。');
        form.reset();
        loadContactThreads(overlay.querySelector('#contactThreads'));
      }).catch(function (err) {
        release();
        showFieldErrors(form, err.errors);
        showAlert(form, err.message || '提交失败，请稍后重试。');
      });
    });
  }

  // ---------------------------------------------------------- 我的订单弹窗（全局，非独立页面）

  var ordersModalEl = null;
  var ordersEscHandler = null;

  function renderOrderActions(order) {
    var html = '';
    if (order.actions.can_rebuy) html += '<button class="btn btn-primary" type="button" data-action="rebuy" data-no="' + esc(order.order_no) + '">再次购买</button>';
    if (order.actions.can_confirm) html += '<button class="btn btn-primary" type="button" data-action="confirm" data-no="' + esc(order.order_no) + '">确认收货</button>';
    if (order.actions.can_cancel) html += '<button class="btn btn-danger" type="button" data-action="cancel" data-no="' + esc(order.order_no) + '">取消订单</button>';
    if (order.actions.can_delete) html += '<button class="btn btn-danger" type="button" data-action="delete" data-no="' + esc(order.order_no) + '">删除订单</button>';
    return html;
  }

  function closeOrdersModal() {
    if (ordersModalEl) { ordersModalEl.remove(); ordersModalEl = null; }
    if (ordersEscHandler) { document.removeEventListener('keydown', ordersEscHandler); ordersEscHandler = null; }
  }

  function openOrdersModal() {
    if (!state.authenticated) { global.location.href = authUrl('login', currentPath()); return; }
    closeOrdersModal();

    var overlay = document.createElement('div');
    overlay.className = 'modal orders-modal';
    overlay.id = 'ordersModal';
    overlay.innerHTML =
      '<div class="modal-backdrop" data-orders-close></div>' +
      '<div class="modal-card orders-modal__card" role="dialog" aria-modal="true" aria-labelledby="ordersModalTitle">' +
        '<button type="button" class="modal-close" data-orders-close aria-label="关闭">&times;</button>' +
        '<h3 class="modal-title" id="ordersModalTitle">我的订单</h3>' +
        '<div class="orders-modal__list" id="ordersModalList"><p class="orders-modal__loading">加载中…</p></div>' +
      '</div>' +
      orderDetailModal();
    document.body.appendChild(overlay);
    ordersModalEl = overlay;

    var orders = [];
    var listBox = overlay.querySelector('#ordersModalList');

    function findOrder(no) { return orders.filter(function (o) { return o.order_no === no; })[0]; }

    function closeDetail() {
      var m = overlay.querySelector('#orderDetailModal');
      if (m) m.hidden = true;
    }

    function openDetail(order) {
      var addr = '';
      if (order.recipient_name || order.recipient_address) {
        addr = '<div class="detail-addr">' +
          '<span class="addr-badge">收</span>' +
          '<span class="detail-addr-name">' + esc(order.recipient_name) + '</span>' +
          '<span class="detail-addr-sep">，</span>' +
          '<span class="detail-addr-phone">' + esc(maskPhone(order.recipient_phone)) + '</span>' +
          '<span class="detail-addr-sep">，</span>' +
          '<span class="detail-addr-address">' + esc(order.recipient_address) + '</span>' +
        '</div>';
      }
      if (order.remark) {
        addr += '<div class="detail-remark"><span class="detail-label">订单备注：</span>' + esc(order.remark) + '</div>';
      }
      overlay.querySelector('#detailOrderNo').textContent = order.order_no;
      overlay.querySelector('#detailItems').innerHTML = (order.items || []).map(orderItemRow).join('');
      overlay.querySelector('#detailTimeline').innerHTML = orderTimeline(order);
      overlay.querySelector('#detailAddr').innerHTML = addr;
      overlay.querySelector('#detailActions').innerHTML = renderOrderActions(order);
      overlay.querySelector('#orderDetailModal').hidden = false;
      bindDetailActions();
    }

    function bindDetailActions() {
      var box = overlay.querySelector('#detailActions');
      if (!box) return;
      Array.prototype.forEach.call(box.querySelectorAll('[data-action]'), function (btn) {
        btn.addEventListener('click', function () {
          var action = btn.getAttribute('data-action');
          var no = btn.getAttribute('data-no');
          if (action === 'rebuy') {
            MallAPI.orderRepurchase(no).then(function () {
              global.location.href = page('checkout', 'source=repurchase');
            }).catch(function (err) { flash(err.message || '操作失败。', true); });
            return;
          }
          var confirmText = action === 'delete' ? '确定删除这条订单记录吗？' : '确定执行该操作吗？';
          if (!global.confirm(confirmText)) return;
          var req = action === 'confirm' ? MallAPI.orderConfirm(no)
            : action === 'cancel' ? MallAPI.orderCancel(no)
            : MallAPI.orderDelete(no);
          req.then(function (res) { flash(res.message || '操作成功。'); closeDetail(); loadOrders(); })
            .catch(function (err) { flash(err.message || '操作失败。', true); });
        });
      });
    }

    function bindCards() {
      Array.prototype.forEach.call(listBox.querySelectorAll('[data-detail-no]'), function (card) {
        var open = function () {
          var order = findOrder(card.getAttribute('data-detail-no'));
          if (order) openDetail(order);
        };
        card.addEventListener('click', open);
        card.addEventListener('keydown', function (e) {
          if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); open(); }
        });
      });
      Array.prototype.forEach.call(overlay.querySelectorAll('[data-order-close]'), function (el) {
        el.addEventListener('click', closeDetail);
      });
    }

    function loadOrders() {
      MallAPI.orders().then(function (data) {
        orders = data.orders || [];
        if (!orders.length) {
          listBox.innerHTML = UI.empty('暂无订单', '去逛逛，看看有什么喜欢的好物。');
          return;
        }
        listBox.innerHTML = '<div class="order-list">' + orders.map(orderCard).join('') + '</div>';
        bindCards();
      }).catch(function (err) { listBox.innerHTML = UI.failure(err); });
    }

    Array.prototype.forEach.call(overlay.querySelectorAll('[data-orders-close]'), function (el) {
      el.addEventListener('click', closeOrdersModal);
    });
    ordersEscHandler = function (event) { if (event.key === 'Escape') closeOrdersModal(); };
    document.addEventListener('keydown', ordersEscHandler);

    loadOrders();
  }

  // ---------------------------------------------------------- 启动路由

  var routes = {
    'mall-shop': renderShop,
    'mall-product': renderProduct,
    'mall-cart': renderCart,
    'mall-checkout': renderCheckout,
    // 订单 / 账户已并入博客统一用户中心（/accounts/profile/），旧 SPA 页跳转过去
    'mall-orders': function () { global.location.replace(P.profile); },
    'mall-account': function () { global.location.replace(P.profile); }
  };

  function boot() {
    MallAPI.ensureCsrf().then(MallAPI.me).then(function (me) {
      state.authenticated = !!me.authenticated;
      state.me = me.customer || null;
      state.cartCount = me.cart_count || 0;
      mountChrome();
      var handler = routes[document.body.dataset.page];
      if (handler) handler();
    }).catch(function (err) {
      mountChrome();
      mount(UI.failure(err));
    });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', boot);
  } else {
    boot();
  }

  global.MallApp = { state: state, page: page };
})(window);
