/* 纯前端渲染层：公共壳（导航/页脚）、侧栏、卡片、分页、状态提示。 */
(function (global) {
  'use strict';

  // 页面根：由 Django 的 /app/ 托管时用 /app/；frontend/ 单独挂在别的端口时用相对路径
  var PAGE_BASE = (global.API && global.API.base) ? '' : '/app/';
  var P = {
    index: PAGE_BASE + 'index.html',
    gallery: PAGE_BASE + 'gallery.html',
    about: PAGE_BASE + 'about.html',
    news: PAGE_BASE + 'news.html',
    culture: PAGE_BASE + 'culture.html',
    search: PAGE_BASE + 'search.html',
    login: PAGE_BASE + 'login.html',
    register: PAGE_BASE + 'register.html',
    reset: PAGE_BASE + 'password-reset.html',
    profile: PAGE_BASE + 'profile.html',
    password: PAGE_BASE + 'password-change.html'
  };

  function esc(value) {
    return String(value === undefined || value === null ? '' : value)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }

  function navLink(key, label) {
    var active = document.body.dataset.nav === key ? ' is-active' : '';
    return '<a href="' + P[key] + '" class="nav-link' + active + '">' + label + '</a>';
  }

  // 互通入口：仅本机调试（localhost / 127.0.0.1）显示，线上域名自动隐藏
  function crossLink() {
    var host = global.location.hostname;
    if (host === 'localhost' || host === '127.0.0.1') {
      return '<a href="http://127.0.0.1:8012/" class="nav-link">home_blog</a>';
    }
    return '';
  }

  function renderHeader() {
    return '' +
      '<header class="site-header" id="siteHeader">' +
        '<div class="container header-inner">' +
          '<a class="brand" href="' + P.index + '">' +
            '<span class="brand-mark" aria-hidden="true">匡</span>' +
            '<span class="brand-text"><strong>匡·博客</strong><small>KUANG BLOG</small></span>' +
          '</a>' +
          '<button class="nav-toggle" id="navToggle" type="button" aria-expanded="false" ' +
            'aria-controls="navPanel" aria-label="展开菜单"><span></span><span></span><span></span></button>' +
          '<div class="nav-panel" id="navPanel">' +
            '<nav class="main-nav" aria-label="主导航">' +
              navLink('index', '首页') + navLink('gallery', '图片') + navLink('about', '简介') +
              navLink('news', '新闻') + navLink('culture', '文化') + crossLink() +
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
              '<div class="auth-area" id="authArea">' +
                '<a class="btn btn-ghost" href="' + P.login + '">登录</a>' +
                '<a class="btn btn-primary" href="' + P.register + '">注册</a>' +
              '</div>' +
            '</div>' +
          '</div>' +
        '</div>' +
      '</header>';
  }

  function renderFooter(site) {
    site = site || {};
    var tags = (site.tags || []).map(function (tag) {
      return '<a class="tag" href="' + P.search + '?q=' + encodeURIComponent(tag.name) + '">' +
        esc(tag.name) + '</a>';
    }).join('') || '<a class="tag" href="' + P.index + '">等待第一篇</a>';

    return '' +
      '<footer class="site-footer">' +
        '<div class="container footer-grid">' +
          '<div class="footer-col footer-brand">' +
            '<a class="brand brand--footer" href="' + P.index + '">' +
              '<span class="brand-mark" aria-hidden="true">匡</span>' +
              '<span class="brand-text"><strong>匡·博客</strong><small>KUANG BLOG</small></span>' +
            '</a>' +
            '<p>一个不太着急的个人博客：写新闻背后的细节，也写文化里的余味；用照片存档日常，用简介交代自己。</p>' +
            '<p class="footer-quote">“慢慢写，慢慢看。”</p>' +
          '</div>' +
          '<div class="footer-col"><h3>快速导航</h3><ul class="footer-links">' +
            '<li><a href="' + P.index + '">首页</a></li>' +
            '<li><a href="' + P.gallery + '">图片</a></li>' +
            '<li><a href="' + P.about + '">简介</a></li>' +
            '<li><a href="' + P.news + '">新闻</a></li>' +
            '<li><a href="' + P.culture + '">文化</a></li>' +
          '</ul></div>' +
          '<div class="footer-col"><h3>热门标签</h3>' +
            '<div class="tag-cloud tag-cloud--footer">' + tags + '</div>' +
          '</div>' +
          '<div class="footer-col footer-col--subscribe"><h3>订阅更新</h3>' +
            '<p>每周一封邮件，整理本周的文章与影像。</p>' +
            '<form class="subscribe-form" data-subscribe>' +
              '<input type="email" name="email" placeholder="your@email.com" required aria-label="邮箱">' +
              '<button class="btn btn-primary" type="submit">订阅</button>' +
            '</form>' +
            '<p class="subscribe-hint" data-subscribe-hint></p>' +
          '</div>' +
        '</div>' +
        '<div class="footer-bottom"><div class="container footer-bottom-inner">' +
          '<span>© 2026 匡·博客 · 用文字与影像记录日常</span>' +
          '<span>Powered by Django REST API · 保持好奇</span>' +
        '</div></div>' +
      '</footer>' +
      '<button class="back-top" id="backTop" type="button" aria-label="回到顶部">↑</button>';
  }

  function renderChromeAuth(user) {
    var box = document.getElementById('authArea');
    if (!box) return;
    if (user && user.username) {
      box.innerHTML =
        '<a class="btn btn-ghost" href="' + P.profile + '">' + esc(user.username) + '</a>' +
        '<button class="btn btn-primary" type="button" data-logout>退出</button>';
      var btn = box.querySelector('[data-logout]');
      btn.addEventListener('click', function () {
        btn.disabled = true;
        global.API.post('/api/auth/logout/').then(function () {
          global.location.href = P.login;
        }).catch(function () {
          btn.disabled = false;
        });
      });
    } else {
      box.innerHTML =
        '<a class="btn btn-ghost" href="' + P.login + '">登录</a>' +
        '<a class="btn btn-primary" href="' + P.register + '">注册</a>';
    }
  }

  function wireChrome() {
    var header = document.getElementById('siteHeader');
    var toggle = document.getElementById('navToggle');
    var panel = document.getElementById('navPanel');
    var backTop = document.getElementById('backTop');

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
        if (event.key === 'Escape') {
          header.classList.remove('is-open');
          toggle.setAttribute('aria-expanded', 'false');
        }
      });
      global.addEventListener('resize', function () {
        if (global.innerWidth > 860) {
          header.classList.remove('is-open');
          toggle.setAttribute('aria-expanded', 'false');
        }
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

    Array.prototype.forEach.call(document.querySelectorAll('[data-subscribe]'), function (form) {
      var hint = form.parentNode.querySelector('[data-subscribe-hint]');
      form.addEventListener('submit', function (event) {
        event.preventDefault();
        var input = form.querySelector('input[type=email]');
        var value = (input.value || '').trim();
        if (!value) {
          if (hint) { hint.textContent = '请填写邮箱。'; hint.classList.add('is-error'); }
          return;
        }
        if (hint) {
          hint.textContent = '订阅成功（演示，不会真的发信）。';
          hint.classList.remove('is-error');
        }
        input.value = '';
      });
    });
  }

  function mountChrome(options) {
    options = options || {};
    var headerMount = document.getElementById('headerMount');
    var footerMount = document.getElementById('footerMount');
    if (headerMount) headerMount.outerHTML = renderHeader();
    if (footerMount) footerMount.outerHTML = renderFooter(options.site);
    wireChrome();

    var searchInput = document.querySelector('.header-search input');
    if (searchInput && options.q) searchInput.value = options.q;

    return global.API.get('/api/me/').then(function (data) {
      renderChromeAuth(data.authenticated ? data.user : null);
      return data;
    }).catch(function () {
      renderChromeAuth(null);
      return { authenticated: false };
    });
  }

  function chip(category) {
    return '<a class="chip chip--' + esc(category.slug) + '" href="' + esc(category.url) + '">' +
      esc(category.name) + '</a>';
  }

  function articleCard(item) {
    return '' +
      '<article class="post-card">' +
        '<a class="post-media" href="' + esc(item.url) + '" tabindex="-1" aria-hidden="true">' +
          '<img src="' + esc(asset(item.cover)) + '" alt="' + esc(item.title) + '" loading="lazy">' +
        '</a>' +
        '<div class="post-body">' + chip(item.category) +
          '<h3 class="post-title"><a href="' + esc(item.url) + '">' + esc(item.title) + '</a></h3>' +
          '<p class="post-summary">' + esc(item.summary) + '</p>' +
          '<div class="meta meta--card">' +
            '<span>' + esc(item.date) + '</span>' +
            '<span>' + item.read_minutes + ' 分钟</span>' +
            '<span>' + item.views + ' 阅读</span>' +
          '</div>' +
        '</div>' +
      '</article>';
  }

  function postRow(item) {
    return '' +
      '<article class="post-row">' +
        '<a class="row-media" href="' + esc(item.url) + '" tabindex="-1" aria-hidden="true">' +
          '<img src="' + esc(asset(item.cover)) + '" alt="' + esc(item.title) + '" loading="lazy">' +
        '</a>' +
        '<div class="row-body">' +
          '<div class="row-top">' + chip(item.category) +
            '<span class="row-date">' + esc(item.date) + '</span>' +
          '</div>' +
          '<h2 class="row-title"><a href="' + esc(item.url) + '">' + esc(item.title) + '</a></h2>' +
          '<p class="row-summary">' + esc(item.summary) + '</p>' +
          '<div class="meta meta--card">' +
            '<span>' + item.read_minutes + ' 分钟读完</span>' +
            '<span>' + item.views + ' 次阅读</span>' +
            (item.tags && item.tags.length ? '<span>' + esc(item.tags.join(' · ')) + '</span>' : '') +
          '</div>' +
        '</div>' +
      '</article>';
  }

  function sidebarLeft(categories, tags, activeSlug) {
    var cats = (categories || []).map(function (cat) {
      var active = activeSlug && cat.slug === activeSlug ? ' is-active' : '';
      return '<li><a href="' + esc(cat.url) + '" class="' + active.trim() + '">' +
        '<span>' + esc(cat.name) + '</span><em>' + (cat.count || 0) + '</em></a></li>';
    }).join('') || '<li class="cat-list__empty">暂无栏目</li>';

    var tagHtml = (tags || []).map(function (tag) {
      return '<a class="tag" href="' + P.search + '?q=' + encodeURIComponent(tag.name) + '">' +
        esc(tag.name) + '</a>';
    }).join('') || '<p class="widget-empty">还没有标签。</p>';

    return '' +
      '<aside class="sidebar sidebar--left" aria-label="左侧栏">' +
        '<section class="widget widget--nav"><h2 class="widget-title">栏目导航</h2>' +
          '<ul class="cat-list">' + cats + '</ul></section>' +
        '<section class="widget"><h2 class="widget-title">标签云</h2>' +
          '<div class="tag-cloud">' + tagHtml + '</div></section>' +
        '<section class="widget widget--note"><h2 class="widget-title">写在前面</h2>' +
          '<p>这里收着一些不太着急的文字：新闻的边角、文化的余味、照片背后的天气。</p>' +
          '<a class="widget-link" href="' + P.about + '">认识博主 →</a></section>' +
      '</aside>';
  }

  function sidebarRight(hot, stats) {
    var items = (hot || []).map(function (item, index) {
      return '<li><a href="' + esc(item.url) + '">' +
        '<span class="hot-index">' + String(index + 1).padStart(2, '0') + '</span>' +
        '<span class="hot-text"><strong>' + esc(item.title) + '</strong>' +
        '<small>' + item.views + ' 次阅读 · ' + esc(item.category.name) + '</small></span>' +
        '</a></li>';
    }).join('') || '<li class="widget-empty">暂无文章。</li>';

    stats = stats || { articles: 0, photos: 0, categories: 0, views: 0 };
    return '' +
      '<aside class="sidebar sidebar--right" aria-label="右侧栏">' +
        '<section class="widget widget--hot"><h2 class="widget-title">热门阅读</h2>' +
          '<ol class="hot-list">' + items + '</ol></section>' +
        '<section class="widget widget--stats"><h2 class="widget-title">站点数据</h2>' +
          '<div class="stats-grid">' +
            '<div><strong>' + stats.articles + '</strong><span>篇文章</span></div>' +
            '<div><strong>' + stats.photos + '</strong><span>张照片</span></div>' +
            '<div><strong>' + stats.categories + '</strong><span>个栏目</span></div>' +
            '<div><strong>' + stats.views + '</strong><span>次阅读</span></div>' +
          '</div></section>' +
        '<section class="widget widget--subscribe"><h2 class="widget-title">订阅更新</h2>' +
          '<p>每周一封邮件，整理本周的文章与影像。</p>' +
          '<form class="subscribe-form" data-subscribe>' +
            '<input type="email" name="email" placeholder="你的邮箱" required aria-label="邮箱">' +
            '<button class="btn btn-primary" type="submit">订阅</button></form>' +
          '<p class="subscribe-hint" data-subscribe-hint></p></section>' +
      '</aside>';
  }

  function pagination(page, baseUrl, query) {
    if (!page || page.total_pages <= 1) return '';
    query = query || {};
    var qs = function (num) {
      var parts = ['page=' + num];
      Object.keys(query).forEach(function (key) {
        if (query[key]) parts.push(key + '=' + encodeURIComponent(query[key]));
      });
      return baseUrl + '?' + parts.join('&');
    };

    var links = page.has_previous
      ? '<a class="page-link" href="' + qs(page.previous) + '">上一页</a>'
      : '<span class="page-link is-disabled">上一页</span>';

    (page.pages || []).forEach(function (num) {
      links += num === page.number
        ? '<span class="page-link is-current" aria-current="page">' + num + '</span>'
        : '<a class="page-link" href="' + qs(num) + '">' + num + '</a>';
    });

    links += page.has_next
      ? '<a class="page-link" href="' + qs(page.next) + '">下一页</a>'
      : '<span class="page-link is-disabled">下一页</span>';

    return '<nav class="pagination" aria-label="分页">' + links + '</nav>';
  }

  function banner(eyebrow, title, text, meta, extraClass) {
    return '<section class="page-banner ' + (extraClass || '') + '">' +
      '<span class="eyebrow">' + esc(eyebrow) + '</span>' +
      '<h1>' + esc(title) + '</h1>' +
      (text ? '<p>' + esc(text) + '</p>' : '') +
      (meta ? '<div class="banner-meta">' + esc(meta) + '</div>' : '') +
      '</section>';
  }

  function empty(title, text) {
    return '<div class="empty-state"><h3>' + esc(title) + '</h3>' +
      '<p>' + esc(text || '') + '</p></div>';
  }

  function loading(text) {
    return '<div class="page-state">' + esc(text || '正在加载…') + '</div>';
  }

  function failure(error) {
    return '<div class="empty-state"><h3>加载失败</h3><p>' +
      esc((error && error.message) || '请稍后刷新重试。') + '</p></div>';
  }

  function asset(url) {
    url = String(url || '');
    if (!url) return '';
    // 接口单独部署在别的端口时，/static/ 与 /media/ 要指回后端
    if (global.API && global.API.base && /^(\/static\/|\/media\/)/.test(url)) {
      return global.API.base + url;
    }
    return url;
  }

  function layout(left, content, right) {
    return '<div class="container layout">' + left + '<div class="content-col">' + content +
      '</div>' + right + '</div>';
  }

  global.UI = {
    P: P,
    esc: esc,
    asset: asset,
    mountChrome: mountChrome,
    chip: chip,
    articleCard: articleCard,
    postRow: postRow,
    sidebarLeft: sidebarLeft,
    sidebarRight: sidebarRight,
    pagination: pagination,
    banner: banner,
    empty: empty,
    loading: loading,
    failure: failure,
    layout: layout
  };
}(window));
