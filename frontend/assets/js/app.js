/* 页面路由：按 body[data-page] 拉对应接口并渲染。 */
(function (global) {
  'use strict';

  var API = global.API;
  var UI = global.UI;
  var siteCache = null;

  function query(name) {
    return new URLSearchParams(global.location.search).get(name) || '';
  }

  function root() { return document.getElementById('pageRoot'); }

  function qs(selector, scope) { return (scope || document).querySelector(selector); }

  function qsa(selector, scope) {
    return Array.prototype.slice.call((scope || document).querySelectorAll(selector));
  }

  function setRoot(html) {
    var node = root();
    if (node) node.innerHTML = html;
    wireSubscribe(node);
  }

  function wireSubscribe(scope) {
    if (!scope) return;
    Array.prototype.forEach.call(scope.querySelectorAll('[data-subscribe]'), function (form) {
      var hint = form.parentNode.querySelector('[data-subscribe-hint]');
      form.addEventListener('submit', function (event) {
        event.preventDefault();
        var input = form.querySelector('input[type=email]');
        if (!input.value.trim()) {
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

  /* ---------------------------------------------------------- 首页 */
  function bannerBlock(items) {
    items = items || [];
    if (!items.length) return '';

    var slides = items.map(function (item) {
      return '<article class="carousel-slide">' +
        '<img src="' + UI.esc(UI.asset(item.image)) + '" alt="' + UI.esc(item.title) + '">' +
        '<div class="carousel-overlay" aria-hidden="true"></div>' +
        '<div class="carousel-body">' +
          '<h2 class="carousel-title">' + UI.esc(item.title) + '</h2>' +
        '</div></article>';
    }).join('');

    var controls = '';
    if (items.length > 1) {
      var dots = items.map(function (_, index) {
        return '<button class="carousel-dot" type="button" data-carousel-index="' + index +
          '" aria-label="第 ' + (index + 1) + ' 张"></button>';
      }).join('');
      controls =
        '<button class="carousel-arrow carousel-arrow--prev" type="button" data-carousel-prev aria-label="上一张">‹</button>' +
        '<button class="carousel-arrow carousel-arrow--next" type="button" data-carousel-next aria-label="下一张">›</button>' +
        '<div class="carousel-dots" data-carousel-dots role="tablist" aria-label="轮播切换">' + dots + '</div>';
    }

    return '<div class="carousel home-banner-unit" id="homeCarousel" data-carousel data-interval="4000">' +
      '<div class="carousel-track">' + slides + '</div>' + controls + '</div>';
  }

  function initCarousel(scope) {
    var carousel = qs('[data-carousel]', scope);
    if (!carousel) return;
    var track = qs('.carousel-track', carousel);
    var slides = qsa('.carousel-slide', carousel);
    var dots = qsa('[data-carousel-index]', carousel);
    var prev = qs('[data-carousel-prev]', carousel);
    var next = qs('[data-carousel-next]', carousel);
    if (!track || slides.length <= 1) return;

    var index = 0;
    var timer = null;
    var reduceMotion = global.matchMedia &&
      global.matchMedia('(prefers-reduced-motion: reduce)').matches;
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
      if (timer) { clearInterval(timer); timer = null; }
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

  function renderIndex(site) {
    var page = Number(query('page') || 1);
    setRoot(UI.loading());
    API.get('/api/home/?page=' + page).then(function (data) {
      site = data.site || site;
      var filters = '<a class="filter is-active" href="' + UI.P.index + '">全部</a>' +
        data.categories.map(function (cat) {
          return '<a class="filter" href="' + UI.esc(cat.url) + '">' + UI.esc(cat.name) + '</a>';
        }).join('');

      var cards = data.articles.map(UI.articleCard).join('') ||
        UI.empty('还没有文章', '先在后台发布一篇，或者运行 seed_demo 灌入示例内容。');

      var bannerItems = data.banners || [];
      var content = bannerBlock(bannerItems) +
        '<section class="section"><header class="section-head">' +
          '<div class="section-title"><span class="eyebrow">LATEST</span><h2>最新文章</h2>' +
            '<p class="section-sub">共 ' + data.total + ' 篇，按时间倒序</p></div>' +
          '<div class="filters">' + filters + '</div>' +
        '</header><div class="post-grid">' + cards + '</div>' +
        UI.pagination(data.page, UI.P.index, {}) + '</section>';

      setRoot(UI.layout(UI.sidebarLeft(site.categories, site.tags, ''),
        content, UI.sidebarRight(site.hot_articles, site.stats)));
      initCarousel(root());
    }).catch(function (error) {
      setRoot(UI.failure(error));
    });
  }

  /* ---------------------------------------------------------- 栏目 / 新闻 / 文化 */
  function renderList(site) {
    var fixed = document.body.dataset.category || '';
    var slug = fixed || query('slug');
    if (!slug) {
      setRoot('<div class="container">' + UI.empty('没有指定栏目', '请从左侧栏目导航进入。') + '</div>');
      return;
    }
    var page = Number(query('page') || 1);
    var base = global.location.pathname;

    setRoot(UI.loading());
    API.get('/api/articles/?category=' + encodeURIComponent(slug) + '&page=' + page)
      .then(function (data) {
        site = data.site || site;
        if (!data.category) throw new Error('栏目不存在');
        var cat = data.category;
        var banner = UI.banner('CATEGORY', cat.name, cat.intro || '这个栏目正在慢慢写。',
          '共 ' + data.total + ' 篇文章', 'page-banner--' + cat.slug);
        var rows = data.articles.map(UI.postRow).join('') ||
          UI.empty('这个栏目还没有内容', '去后台「文章」里新增一篇，把「所属栏目」设为「' + cat.name + '」。');

        setRoot(UI.layout(UI.sidebarLeft(site.categories, site.tags, cat.slug),
          banner + '<section class="section"><div class="list-rows">' + rows + '</div>' +
          UI.pagination(data.page, base, {}) + '</section>',
          UI.sidebarRight(site.hot_articles, site.stats)));
      }).catch(function (error) {
        setRoot(UI.failure(error));
      });
  }

  /* ---------------------------------------------------------- 图库 */
  function bindLightbox() {
    var box = document.getElementById('lightbox');
    if (!box) return;
    var img = document.getElementById('lightboxImg');
    var caption = document.getElementById('lightboxCaption');
    var close = box.querySelector('.lightbox-close');
    var lastFocus = null;

    function open(figure) {
      lastFocus = document.activeElement;
      img.src = figure.getAttribute('data-src');
      img.alt = figure.getAttribute('data-caption') || '';
      caption.textContent = figure.getAttribute('data-caption') || '';
      box.hidden = false;
      document.body.classList.add('is-locked');
      close.focus();
    }
    function closeBox() {
      box.hidden = true;
      img.src = '';
      document.body.classList.remove('is-locked');
      if (lastFocus) lastFocus.focus();
    }

    Array.prototype.forEach.call(document.querySelectorAll('.photo'), function (figure) {
      figure.addEventListener('click', function () { open(figure); });
      figure.addEventListener('keydown', function (event) {
        if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); open(figure); }
      });
    });
    close.addEventListener('click', closeBox);
    box.addEventListener('click', function (event) {
      if (event.target === box) closeBox();
    });
    document.addEventListener('keydown', function (event) {
      if (event.key === 'Escape' && !box.hidden) closeBox();
    });
  }

  function renderGallery(site) {
    setRoot(UI.loading());
    API.get('/api/gallery/').then(function (data) {
      site = data.site || site;
      var figures = data.photos.map(function (photo) {
        return '<figure class="photo" data-src="' + UI.esc(UI.asset(photo.image)) + '" ' +
          'data-caption="' + UI.esc(photo.title) + '" tabindex="0" role="button" ' +
          'aria-label="查看大图：' + UI.esc(photo.title) + '">' +
          '<img src="' + UI.esc(UI.asset(photo.image)) + '" alt="' + UI.esc(photo.title) + '" loading="lazy">' +
          '<figcaption><strong>' + UI.esc(photo.title) + '</strong>' +
          (photo.description ? '<span>' + UI.esc(photo.description) + '</span>' : '') +
          '</figcaption></figure>';
      }).join('') || UI.empty('图库还是空的', '运行 seed_demo 可以载入示例照片。');

      setRoot(UI.layout(UI.sidebarLeft(site.categories, site.tags, ''),
        UI.banner('GALLERY', '图片',
          '一些走过的街、遇到的光、碰巧按下快门的瞬间。点开可以看大图。',
          '共 ' + data.total + ' 张照片', 'page-banner--gallery') +
        '<section class="section"><div class="gallery-grid">' + figures + '</div></section>' +
        '<div class="lightbox" id="lightbox" hidden>' +
          '<button class="lightbox-close" type="button" aria-label="关闭大图">×</button>' +
          '<figure class="lightbox-figure"><img id="lightboxImg" alt="">' +
          '<figcaption id="lightboxCaption"></figcaption></figure></div>',
        UI.sidebarRight(site.hot_articles, site.stats)));
      bindLightbox();
    }).catch(function (error) {
      setRoot(UI.failure(error));
    });
  }

  /* ---------------------------------------------------------- 详情 */
  function renderArticle(site) {
    var slug = query('slug');
    if (!slug) {
      setRoot('<div class="container">' + UI.empty('没有指定文章', '请从文章列表进入。') + '</div>');
      return;
    }
    setRoot(UI.loading());
    API.get('/api/articles/' + encodeURIComponent(slug) + '/').then(function (data) {
      site = data.site || site;
      var item = data.article;
      var tags = item.tags.length
        ? '<div class="article-tags"><span>标签</span>' + item.tags.map(function (tag) {
            return '<a class="tag" href="' + UI.P.search + '?q=' + encodeURIComponent(tag) + '">' +
              UI.esc(tag) + '</a>';
          }).join('') + '</div>' : '';

      var related = data.related.length
        ? '<section class="section related"><header class="section-head">' +
            '<div class="section-title"><span class="eyebrow">RELATED</span><h2>同类文章</h2></div>' +
          '</header><div class="post-grid">' +
            data.related.map(UI.articleCard).join('') + '</div></section>' : '';

      var content =
        '<div class="breadcrumb"><a href="' + UI.P.index + '">首页</a><span>/</span>' +
          '<a href="' + UI.esc(item.category.url) + '">' + UI.esc(item.category.name) + '</a>' +
          '<span>/</span><span class="breadcrumb-current">' + UI.esc(item.title) + '</span></div>' +
        '<article class="article"><header class="article-head">' + UI.chip(item.category) +
          '<h1 class="article-title">' + UI.esc(item.title) + '</h1>' +
          '<p class="article-dek">' + UI.esc(item.summary) + '</p>' +
          '<div class="meta article-meta"><span>作者：' + UI.esc(item.author) + '</span>' +
            '<span>' + UI.esc(item.date_cn) + '</span>' +
            '<span>' + item.read_minutes + ' 分钟读完</span>' +
            '<span>' + item.views + ' 次阅读</span></div></header>' +
          (item.cover ? '<figure class="article-cover"><img src="' + UI.esc(UI.asset(item.cover)) +
            '" alt="' + UI.esc(item.title) + '"></figure>' : '') +
          '<div class="article-body">' + item.content_html + '</div>' +
          '<footer class="article-foot">' + tags +
            '<div class="article-actions">' +
              '<a class="btn btn-ghost" href="' + UI.esc(item.category.url) + '">返回「' +
                UI.esc(item.category.name) + '」</a>' +
              '<button class="btn btn-primary" type="button" data-copy-link>复制本文链接</button>' +
            '</div></footer></article>' +
        '<section class="author-card"><div class="author-avatar" aria-hidden="true">匡</div>' +
          '<div><h3>匡</h3><p>写字的人。拍一点照片，记一点新闻，读一点文化。目前在这个博客上练习把话说清楚。</p></div>' +
        '</section>' + related +
        '<div class="copy-toast" id="copyToast" role="status" hidden>链接已复制</div>';

      setRoot(UI.layout(UI.sidebarLeft(site.categories, site.tags, item.category.slug),
        content, UI.sidebarRight(site.hot_articles, site.stats)));
      document.title = item.title + ' · 匡·博客';
      bindCopyLink();
    }).catch(function (error) {
      setRoot(UI.failure(error));
    });
  }

  function bindCopyLink() {
    var btn = document.querySelector('[data-copy-link]');
    if (!btn) return;
    btn.addEventListener('click', function () {
      var link = global.location.href;
      var toast = document.getElementById('copyToast');
      function done() {
        if (!toast) return;
        toast.hidden = false;
        setTimeout(function () { toast.hidden = true; }, 1800);
      }
      if (global.navigator.clipboard && global.navigator.clipboard.writeText) {
        global.navigator.clipboard.writeText(link).then(done, function () { done(); });
      } else {
        var input = document.createElement('input');
        input.value = link;
        document.body.appendChild(input);
        input.select();
        try { document.execCommand('copy'); } catch (e) { /* 忽略 */ }
        input.remove();
        done();
      }
    });
  }

  /* ---------------------------------------------------------- 搜索 */
  function renderSearch(site) {
    var q = query('q');
    var page = Number(query('page') || 1);
    setRoot(UI.loading());
    API.get('/api/search/?q=' + encodeURIComponent(q) + '&page=' + page).then(function (data) {
      site = data.site || site;
      var form = '<form class="search-page-form" action="' + UI.P.search + '" method="get" role="search">' +
        '<input type="search" name="q" value="' + UI.esc(data.q) + '" ' +
        'placeholder="输入关键词，如 摄影、文化、城市" aria-label="搜索关键词">' +
        '<button class="btn btn-primary" type="submit">搜索</button></form>';

      var meta = data.q ? '关键词「' + data.q + '」，共找到 ' + data.total + ' 篇' : '';
      var banner = UI.banner('SEARCH', '搜索结果', '', '', 'page-banner--search')
        .replace('</section>', form + (meta ? '<div class="banner-meta">' + UI.esc(meta) + '</div>' : '') + '</section>');

      var rows, emptyText;
      if (data.articles.length) {
        rows = data.articles.map(UI.postRow).join('');
      } else if (data.q) {
        rows = UI.empty('没有找到「' + data.q + '」', '换个词试试，或者从左侧栏目进去翻。');
      } else {
        rows = UI.empty('输入关键词开始搜索', '标题、摘要、正文和标签都会被检索。');
      }

      setRoot(UI.layout(UI.sidebarLeft(site.categories, site.tags, ''),
        banner + '<section class="section"><div class="list-rows">' + rows + '</div>' +
        UI.pagination(data.page, UI.P.search, { q: data.q }) + '</section>',
        UI.sidebarRight(site.hot_articles, site.stats)));
      document.title = data.q ? '搜索：' + data.q + ' · 匡·博客' : '搜索 · 匡·博客';
    }).catch(function (error) {
      setRoot(UI.failure(error));
    });
  }

  /* ---------------------------------------------------------- 关于 */
  function renderAbout(site) {
    var stats = (site && site.stats) || { articles: 0, photos: 0, categories: 0, views: 0 };
    setRoot('' +
      '<section class="about-hero"><div class="container about-hero__inner">' +
        '<div class="about-hero__text"><span class="eyebrow">ABOUT</span><h1>你好，我是匡。</h1>' +
          '<p class="about-lead">一个把「写点东西」当成日常练习的人。白天处理信息和琐事，晚上把这些整理成能读的句子。' +
            '这个博客分成几块：<strong>图片</strong>放随手拍下的光，<strong>新闻</strong>记正在发生的事，' +
            '<strong>文化</strong>聊聊书、电影和旧物，剩下的都归到随笔里。</p>' +
          '<div class="about-actions"><a class="btn btn-primary" href="' + UI.P.index + '">去看看文章</a>' +
            '<a class="btn btn-ghost" href="' + UI.P.gallery + '">翻翻图库</a></div></div>' +
        '<div class="about-hero__card"><div class="about-avatar" aria-hidden="true">匡</div>' +
          '<dl class="about-facts">' +
            '<div><dt>身份</dt><dd>写作者 / 记录者</dd></div>' +
            '<div><dt>常驻</dt><dd>杭州</dd></div>' +
            '<div><dt>偏爱</dt><dd>街头摄影、非虚构、旧书店</dd></div>' +
            '<div><dt>更新节奏</dt><dd>每周 1–2 篇</dd></div>' +
          '</dl></div></div></section>' +
      '<div class="container">' +
        '<section class="about-stats">' +
          '<div class="about-stat"><strong>' + stats.articles + '</strong><span>篇文章</span></div>' +
          '<div class="about-stat"><strong>' + stats.photos + '</strong><span>张照片</span></div>' +
          '<div class="about-stat"><strong>' + stats.categories + '</strong><span>个栏目</span></div>' +
          '<div class="about-stat"><strong>' + stats.views + '</strong><span>次阅读</span></div>' +
        '</section>' +
        '<section class="about-section"><h2>这个博客想做什么</h2><div class="about-cards">' +
          '<article class="about-card"><span class="about-card__num">01</span><h3>把事说清楚</h3>' +
            '<p>新闻不追热度，先把时间、地点、人物、因果写明白，再谈观点。</p></article>' +
          '<article class="about-card"><span class="about-card__num">02</span><h3>把光留下来</h3>' +
            '<p>照片是备忘录。一个下午的光线、一条街的语气，比形容词可靠。</p></article>' +
          '<article class="about-card"><span class="about-card__num">03</span><h3>把话写慢一点</h3>' +
            '<p>不为了更新而更新。写不动的时候就去看书，回来再写。</p></article>' +
        '</div></section>' +
        '<section class="about-section"><h2>时间线</h2><ul class="timeline">' +
          '<li><span class="timeline-year">2024</span><div><h3>开始拍照</h3>' +
            '<p>从一台二手相机开始，习惯在通勤路上多绕一个路口。</p></div></li>' +
          '<li><span class="timeline-year">2025</span><div><h3>开始写非虚构</h3>' +
            '<p>给本地小刊物写街头观察，学会了先采访再动笔。</p></div></li>' +
          '<li><span class="timeline-year">2026</span><div><h3>搭了这个博客</h3>' +
            '<p>用 Django 从零写完，页面不复杂，但每一块都能自己改。</p></div></li>' +
        '</ul></section>' +
        '<section class="about-cta"><div><h2>有想聊的？</h2>' +
          '<p>选题、照片、或者只是想打个招呼，都欢迎。</p></div>' +
          '<a class="btn btn-primary" href="' + UI.P.register + '">注册后留言</a></section>' +
      '</div>');
  }

  /* ---------------------------------------------------------- 个人中心 */
  function renderProfile(site) {
    setRoot(UI.loading());
    API.get('/api/me/').then(function (data) {
      if (!data.authenticated) {
        global.location.href = UI.P.login;
        return;
      }
      var user = data.user;
      var rows = data.my_articles.map(function (item) {
        return '<article class="post-row post-row--plain"><div class="row-body">' +
          '<div class="row-top">' + UI.chip(item.category) +
            '<span class="row-date">' + UI.esc(item.date) + '</span></div>' +
          '<h2 class="row-title"><a href="' + UI.esc(item.url) + '">' + UI.esc(item.title) + '</a></h2>' +
          '<div class="meta meta--card"><span>' + item.views + ' 次阅读</span>' +
            '<span>' + item.read_minutes + ' 分钟</span></div></div></article>';
      }).join('') || UI.empty('你还没有写过文章', '到后台 /admin/ 发布第一篇。');

      setRoot(UI.layout(UI.sidebarLeft(site.categories, site.tags, ''),
        '<section class="profile-card"><div class="profile-avatar" aria-hidden="true">' +
          UI.esc((user.username || '?').slice(0, 1)) + '</div>' +
          '<div class="profile-info"><h1>' + UI.esc(user.username) + '</h1>' +
            '<p class="profile-meta"><span>' + UI.esc(user.email || '未填写邮箱') + '</span>' +
              '<span>加入于 ' + UI.esc(user.date_joined) + '</span></p>' +
            '<div class="profile-actions"><a class="btn btn-ghost" href="' + UI.P.index + '">回到首页</a>' +
              '<a class="btn btn-ghost" href="' + UI.P.password + '">修改密码</a>' +
              '<button class="btn btn-primary" type="button" data-profile-logout>退出登录</button></div>' +
          '</div></section>' +
        '<section class="section"><header class="section-head"><div class="section-title">' +
          '<span class="eyebrow">MY POSTS</span><h2>我的文章</h2></div></header>' +
          '<div class="list-rows">' + rows + '</div></section>',
        UI.sidebarRight(site.hot_articles, site.stats)));

      var logout = document.querySelector('[data-profile-logout]');
      if (logout) {
        logout.addEventListener('click', function () {
          API.post('/api/auth/logout/').then(function () {
            global.location.href = UI.P.login;
          });
        });
      }
    }).catch(function (error) {
      setRoot(UI.failure(error));
    });
  }

  /* ---------------------------------------------------------- 启动 */
  function boot() {
    API.ensureCsrf().then(function () {
      return API.get('/api/site/');
    }).then(function (site) {
      siteCache = site;
      UI.mountChrome({ site: site, q: query('q') });
      route(site);
    }).catch(function (error) {
      UI.mountChrome({});
      route({});
      showApiHint(error);
    });
  }

  /* 后端没启动 / 页面被 file:// 直接打开时，给出可操作的提示 */
  function showApiHint(error) {
    if (!document.body.classList.contains('page-auth')) return;
    var main = document.getElementById('main');
    if (!main || main.querySelector('.api-hint')) return;
    var box = document.createElement('div');
    box.className = 'api-hint';
    box.setAttribute('role', 'alert');
    box.textContent = (error && error.message) ||
      '连不上后端接口：请先运行 python manage.py runserver，再访问 http://127.0.0.1:8000/app/ 下的页面。';
    main.insertBefore(box, main.firstChild);
  }

  function route(site) {
    var page = document.body.dataset.page;
    if (page === 'index') renderIndex(site);
    else if (page === 'list') renderList(site);
    else if (page === 'gallery') renderGallery(site);
    else if (page === 'article') renderArticle(site);
    else if (page === 'search') renderSearch(site);
    else if (page === 'about') renderAbout(site);
    else if (page === 'profile') renderProfile(site);
    else if (page === 'password-change') {
      global.AuthUI.bindPasswordChange();
      API.get('/api/me/').then(function (data) {
        if (!data.authenticated) global.location.href = UI.P.login;
      });
    } else if (page === 'login') {
      global.AuthUI.bindLogin();
      API.get('/api/me/').then(function (data) {
        if (data.authenticated) global.location.href = UI.P.index;
      });
    } else if (page === 'register') {
      global.AuthUI.bindRegister();
      API.get('/api/me/').then(function (data) {
        if (data.authenticated) global.location.href = UI.P.index;
      });
    } else if (page === 'reset') {
      global.AuthUI.bindReset();
    }
  }

  document.addEventListener('DOMContentLoaded', boot);
}(window));
