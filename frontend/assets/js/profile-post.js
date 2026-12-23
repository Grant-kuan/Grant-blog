/* 个人中心「我的投稿」：发表入口弹窗 + 我的投稿列表，对接博客投稿后端。
 *
 * 支持封面图上传、二次编辑与撤回；提交后进入后台审核，不会直接发布到前台。
 * 复用全局 API（Session Cookie + CSRF）与 UI 转义/空态样式。
 */
(function (global) {
  'use strict';

  var API = global.API;
  var UI = global.UI;

  function esc(value) { return UI.esc(value); }

  var STATUS_TONE = {
    pending: 'pending', approved: 'approved', rejected: 'rejected'
  };
  // 待审核 / 已驳回的投稿，作者仍可编辑或撤回；已通过不可再改
  var EDITABLE = ['pending', 'rejected'];

  // ---------------------------------------------------------- 表单小工具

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
    var field = input.closest('.field');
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

  // ---------------------------------------------------------- 渲染片段

  function categoryOptions(cats, current) {
    var html = '<option value="">不限栏目</option>';
    (cats || []).forEach(function (cat) {
      var selected = cat.slug === current ? ' selected' : '';
      html += '<option value="' + esc(cat.slug) + '"' + selected + '>' + esc(cat.name) + '</option>';
    });
    return html;
  }

  function submissionCard(sub) {
    var tags = (sub.tags || []).map(function (tag) {
      return '<span class="tag">' + esc(tag) + '</span>';
    }).join('');
    var category = sub.category ? esc(sub.category.name) : '未指定栏目';
    var note = sub.review_note
      ? '<p class="sub-note">审核备注：' + esc(sub.review_note) + '</p>' : '';
    var statusCls = 'sub-status--' + (STATUS_TONE[sub.status] || 'pending');
    var editable = EDITABLE.indexOf(sub.status) !== -1;

    var cover = sub.cover
      ? '<figure class="sub-cover"><img src="' + esc(sub.cover) + '" alt="' + esc(sub.title) + '" loading="lazy"></figure>'
      : '';

    var actions = editable
      ? '<div class="sub-actions">' +
          '<button type="button" class="btn-link" data-edit="' + sub.id + '">编辑</button>' +
          '<button type="button" class="btn-link btn-link--danger" data-withdraw="' + sub.id + '">撤回</button>' +
        '</div>'
      : '';

    return '' +
      '<article class="sub-card' + (cover ? ' sub-card--with-cover' : '') + '">' +
        cover +
        '<div class="sub-card-body">' +
          '<header class="sub-card-head">' +
            '<span class="sub-title">' + esc(sub.title) + '</span>' +
            '<span class="sub-status ' + statusCls + '">' + esc(sub.status_label) + '</span>' +
          '</header>' +
          (sub.summary ? '<p class="sub-summary">' + esc(sub.summary) + '</p>' : '') +
          '<div class="meta sub-meta"><span>' + category + '</span>' +
            '<span>' + esc(sub.created_at) + '</span></div>' +
          (tags ? '<div class="sub-tags">' + tags + '</div>' : '') +
          note +
          actions +
        '</div>' +
      '</article>';
  }

  function postModal() {
    return '' +
      '<div class="modal" id="postModal" hidden>' +
        '<div class="modal-backdrop" data-post-close></div>' +
        '<div class="modal-card" role="dialog" aria-modal="true" aria-labelledby="postModalTitle">' +
          '<button type="button" class="modal-close" data-post-close aria-label="关闭">&times;</button>' +
          '<h3 class="modal-title" id="postModalTitle">发表新文章</h3>' +
          '<form class="post-form" id="postForm">' +
            '<div class="field"><label for="id_title">标题</label>' +
              '<input class="field-input" id="id_title" name="title" maxlength="120" ' +
              'placeholder="一句话写清你要讲什么"></div>' +
            '<div class="field"><label>封面图（选填）</label>' +
              '<div class="cover-picker">' +
                '<div class="cover-preview" id="coverPreview">' +
                  '<img id="coverPreviewImg" alt="封面预览" hidden>' +
                  '<span class="cover-placeholder">暂无封面</span>' +
                '</div>' +
                '<input type="file" id="id_cover_image" name="cover_image" accept="image/*" hidden>' +
                '<div class="cover-picker-actions">' +
                  '<button type="button" class="btn-link" id="coverChoose">选择图片</button>' +
                  '<button type="button" class="btn-link btn-link--danger" id="coverRemove" hidden>移除</button>' +
                '</div>' +
              '</div>' +
            '</div>' +
            '<div class="field-row two-col">' +
              '<div class="field"><label for="id_category_slug">建议栏目</label>' +
                '<select class="field-input" id="id_category_slug" name="category_slug"></select></div>' +
              '<div class="field"><label for="id_contact_email">联系邮箱（选填）</label>' +
                '<input class="field-input" id="id_contact_email" name="contact_email" type="email" ' +
                'placeholder="便于审核后联系你"></div>' +
            '</div>' +
            '<div class="field"><label for="id_summary">摘要（选填）</label>' +
              '<input class="field-input" id="id_summary" name="summary" maxlength="220" ' +
              'placeholder="一两句话概括文章"></div>' +
            '<div class="field"><label for="id_content">正文</label>' +
              '<textarea class="field-input" id="id_content" name="content" rows="7" ' +
              'placeholder="空行分段，审核通过后会整理发布。"></textarea></div>' +
            '<div class="field"><label for="id_tags">标签（选填）</label>' +
              '<input class="field-input" id="id_tags" name="tags" ' +
              'placeholder="多个标签用英文逗号分隔"></div>' +
            '<div class="info-actions"><button class="btn btn-primary" type="submit">提交投稿</button></div>' +
          '</form>' +
        '</div>' +
      '</div>';
  }

  // ---------------------------------------------------------- 挂载

  function render(container) {
    if (!container) return;

    Promise.all([API.get('/api/submissions/'), API.get('/api/site/')]).then(function (results) {
      var subs = results[0].submissions || [];
      var cats = results[1].categories || [];

      var listHtml = subs.length
        ? '<div class="sub-list">' + subs.map(submissionCard).join('') + '</div>'
        : '<p class="empty-text">还没有投稿，点「发表新文章」写第一篇，审核通过后会发布到博客。</p>';

      container.innerHTML =
        '<section class="section">' +
          '<header class="section-head"><div class="section-title">' +
            '<span class="eyebrow">SUBMISSIONS</span><h2>我的投稿</h2></div>' +
            '<button type="button" class="btn btn-primary" data-post-open>发表新文章</button>' +
          '</header>' +
          listHtml +
          postModal() +
        '</section>';

      bind(container, cats, subs, function () { render(container); });
    }).catch(function (err) {
      container.innerHTML = UI.failure(err);
    });
  }

  function bind(container, cats, subs, reload) {
    var modal = document.getElementById('postModal');
    var form = document.getElementById('postForm');
    var catSelect = document.getElementById('id_category_slug');
    var fileInput = document.getElementById('id_cover_image');
    var previewImg = document.getElementById('coverPreviewImg');
    var previewBox = document.getElementById('coverPreview');
    var placeholder = previewBox.querySelector('.cover-placeholder');
    var chooseBtn = document.getElementById('coverChoose');
    var removeBtn = document.getElementById('coverRemove');
    var titleEl = document.getElementById('id_title');

    var state = { editingId: null, coverRemoved: false, currentCover: '' };

    function setPreview(src) {
      if (src) {
        previewImg.src = src;
        previewImg.hidden = false;
        placeholder.hidden = true;
        removeBtn.hidden = false;
      } else {
        previewImg.removeAttribute('src');
        previewImg.hidden = true;
        placeholder.hidden = false;
        removeBtn.hidden = true;
      }
    }

    function resetCover() {
      state.coverRemoved = false;
      state.currentCover = '';
      fileInput.value = '';
      setPreview('');
    }

    function openModal(sub) {
      clearErrors(form);
      state.editingId = sub ? sub.id : null;
      document.getElementById('postModalTitle').textContent = sub ? '编辑投稿' : '发表新文章';
      catSelect.innerHTML = categoryOptions(cats, sub ? (sub.category && sub.category.slug) : '');
      titleEl.value = sub ? sub.title : '';
      document.getElementById('id_summary').value = sub ? sub.summary : '';
      document.getElementById('id_content').value = sub ? sub.content : '';
      document.getElementById('id_tags').value = (sub && sub.tags || []).join(', ');
      document.getElementById('id_contact_email').value = sub ? sub.contact_email : '';

      state.currentCover = sub ? sub.cover : '';
      state.coverRemoved = false;
      fileInput.value = '';
      setPreview(state.currentCover);
      modal.hidden = false;
    }

    function closeModal() { modal.hidden = true; }

    var openBtn = container.querySelector('[data-post-open]');
    if (openBtn) openBtn.addEventListener('click', function () { openModal(null); });
    Array.prototype.forEach.call(container.querySelectorAll('[data-post-close]'), function (el) {
      el.addEventListener('click', closeModal);
    });

    // 封面选择 / 预览 / 移除
    chooseBtn.addEventListener('click', function () { fileInput.click(); });
    fileInput.addEventListener('change', function () {
      var file = fileInput.files && fileInput.files[0];
      if (!file) return;
      state.coverRemoved = false;
      var reader = new FileReader();
      reader.onload = function (e) { setPreview(e.target.result); };
      reader.readAsDataURL(file);
    });
    removeBtn.addEventListener('click', function () {
      state.coverRemoved = true;
      fileInput.value = '';
      setPreview('');
    });

    // 编辑 / 撤回
    Array.prototype.forEach.call(container.querySelectorAll('[data-edit]'), function (btn) {
      btn.addEventListener('click', function () {
        var sub = subs.filter(function (x) { return String(x.id) === btn.getAttribute('data-edit'); })[0];
        if (sub) openModal(sub);
      });
    });
    Array.prototype.forEach.call(container.querySelectorAll('[data-withdraw]'), function (btn) {
      btn.addEventListener('click', function () {
        var id = btn.getAttribute('data-withdraw');
        if (!global.confirm('确定撤回这篇投稿吗？撤回后将不再进入审核。')) return;
        API.post('/api/submissions/' + id + '/withdraw/').then(reload)
          .catch(function (err) { flash(container, err.message || '撤回失败。', true); });
      });
    });

    form.addEventListener('submit', function (event) {
      event.preventDefault();
      clearErrors(form);

      var payload = new FormData();
      payload.append('title', titleEl.value.trim());
      payload.append('category_slug', catSelect.value);
      payload.append('summary', document.getElementById('id_summary').value.trim());
      payload.append('content', document.getElementById('id_content').value.trim());
      payload.append('tags', document.getElementById('id_tags').value.trim());
      payload.append('contact_email', document.getElementById('id_contact_email').value.trim());

      var file = fileInput.files && fileInput.files[0];
      if (file) {
        payload.append('cover_image', file);
      } else if (state.coverRemoved) {
        payload.append('remove_cover', 'on');
      }

      var url = state.editingId
        ? '/api/submissions/' + state.editingId + '/update/'
        : '/api/submissions/create/';

      var release = markSubmit(form, '提交中…');
      API.post(url, payload).then(function () {
        closeModal();
        reload();
      }).catch(function (err) {
        release();
        showFieldErrors(form, err.errors);
        showAlert(form, err.message || '提交失败，请检查填写内容。');
      });
    });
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

  global.ProfilePost = { render: render };
})(window);
