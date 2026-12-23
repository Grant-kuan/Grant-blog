/* 博客统一用户中心内的商城区块：我的订单 + 收货地址簿。
 *
 * 账号体系与博客统一，商城数据仍由商城后端 /mall/api 提供（MallAPI）。
 * 本模块独立于商城 SPA，可被博客 profile 页直接挂载；复用 UI 转义与样式。
 */
(function (global) {
  'use strict';

  var MallAPI = global.MallAPI;
  var UI = global.UI;

  function esc(value) { return UI.esc(value); }
  function money(value) { return '¥' + Number(value || 0).toFixed(2); }
  function maskPhone(phone) {
    phone = String(phone || '');
    if (phone.length >= 7) return phone.slice(0, 3) + '****' + phone.slice(-4);
    return phone;
  }

  var STATUS_TONE = {
    pending: 'pending', paid: 'paid', shipped: 'shipped',
    done: 'done', cancelled: 'cancelled'
  };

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
      provEl.value = '';
      cityEl.innerHTML = optionList([], '');
      cityEl.disabled = true;
      distEl.innerHTML = optionList([], '');
      distEl.disabled = true;
    }
  }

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

  // ---------------------------------------------------------- 订单卡片 / 详情

  function orderItemMedia(i) {
    return i.image
      ? '<img src="' + UI.asset(i.image) + '" alt="' + esc(i.product_name) + '" loading="lazy">'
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
    if (order.admin_seen_at) nodes.push({ cls: '', label: '已收到订单', time: order.admin_seen_at });
    if (order.shipped_at || order.carrier_label || order.tracking_no) {
      nodes.push({ cls: '', label: '已发货', ship: [order.carrier_label, order.tracking_no].filter(Boolean).join('  ') });
    }
    if (order.completed_at) nodes.push({ cls: 'tl-item--done', label: '已完成', time: order.completed_at });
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

  // ---------------------------------------------------------- 地址卡片 / 弹窗

  function avatarInitial(name) { return (name || '?').charAt(0).toUpperCase(); }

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

  // ---------------------------------------------------------- 挂载入口

  function render(container) {
    if (!container) return;

    Promise.all([MallAPI.me(), MallAPI.orders(), MallAPI.addresses()]).then(function (results) {
      var me = results[0].customer || {};
      var orders = results[1].orders || [];
      var addresses = results[2].addresses || [];

      var ordersHtml = orders.length
        ? '<div class="order-list">' + orders.map(orderCard).join('') + '</div>'
        : '<p class="empty-text">暂无订单，去逛逛，看看有什么喜欢的好物。</p>';

      var addrHtml = addresses.length
        ? '<div class="addr-card-list">' + addresses.map(addressCard).join('') + '</div>'
        : '<p class="empty-text">还没有收货地址，点击「添加地址」新增。</p>';

      container.innerHTML =
        '<section class="section mall-account-sections">' +
          '<header class="section-head"><div class="section-title">' +
            '<span class="eyebrow">MY ORDERS</span><h2>我的订单</h2></div></header>' +
          ordersHtml +
        '</section>' +
        '<section class="section">' +
          '<header class="section-head"><div class="section-title">' +
            '<span class="eyebrow">ADDRESSES</span><h2>收货地址</h2>' +
            '<button type="button" class="btn-link" data-addr-add>添加地址</button></div></header>' +
          addrHtml +
        '</section>' +
        orderDetailModal() + addressModal();

      bindOrders(container, orders);
      bindAddresses(container, addresses, function () { render(container); });
    }).catch(function (err) {
      container.innerHTML = UI.failure(err);
    });
  }

  function bindOrders(container, orders) {
    function findOrder(no) { return orders.filter(function (o) { return o.order_no === no; })[0]; }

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
      if (order.remark) addr += '<div class="detail-remark"><span class="detail-label">订单备注：</span>' + esc(order.remark) + '</div>';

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
              global.location.href = '/mall/mall-checkout.html?source=repurchase';
            }).catch(function (err) { flash(container, err.message || '操作失败。', true); });
            return;
          }
          var confirmText = action === 'delete' ? '确定删除这条订单记录吗？' : '确定执行该操作吗？';
          if (!global.confirm(confirmText)) return;
          var req = action === 'confirm' ? MallAPI.orderConfirm(no)
            : action === 'cancel' ? MallAPI.orderCancel(no)
            : MallAPI.orderDelete(no);
          req.then(function (res) { flash(container, res.message || '操作成功。'); closeModal(); render(container); })
            .catch(function (err) { flash(container, err.message || '操作失败。', true); });
        });
      });
    }

    Array.prototype.forEach.call(container.querySelectorAll('[data-detail-no]'), function (card) {
      var open = function () {
        var order = findOrder(card.getAttribute('data-detail-no'));
        if (order) openModal(order);
      };
      card.addEventListener('click', open);
      card.addEventListener('keydown', function (e) {
        if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); open(); }
      });
    });
    Array.prototype.forEach.call(container.querySelectorAll('[data-order-close]'), function (el) {
      el.addEventListener('click', closeModal);
    });
  }

  function bindAddresses(container, addresses, reload) {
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

    Array.prototype.forEach.call(container.querySelectorAll('[data-modal-close]'), function (el) {
      el.addEventListener('click', closeModal);
    });

    var addBtn = container.querySelector('[data-addr-add]');
    if (addBtn) addBtn.addEventListener('click', function () { openModal(null); });

    Array.prototype.forEach.call(container.querySelectorAll('[data-addr-edit]'), function (btn) {
      btn.addEventListener('click', function () {
        var a = addresses.filter(function (x) { return String(x.id) === btn.getAttribute('data-addr'); })[0];
        if (a) openModal(a);
      });
    });
    Array.prototype.forEach.call(container.querySelectorAll('[data-addr-default]'), function (btn) {
      btn.addEventListener('click', function () {
        MallAPI.addressDefault(btn.getAttribute('data-addr')).then(reload)
          .catch(function (err) { flash(container, err.message || '操作失败。', true); });
      });
    });
    Array.prototype.forEach.call(container.querySelectorAll('[data-addr-delete]'), function (btn) {
      btn.addEventListener('click', function () {
        if (!global.confirm('确定删除该收货地址吗？')) return;
        MallAPI.addressDelete(btn.getAttribute('data-addr')).then(reload)
          .catch(function (err) { flash(container, err.message || '删除失败。', true); });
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
        flash(container, '地址已保存。');
        closeModal();
        reload();
      }).catch(function (err) {
        release();
        showFieldErrors(form, err.errors);
        showAlert(form, err.message || '保存失败，请检查填写内容。');
      });
    });
  }

  global.ProfileMall = { render: render };
})(window);
