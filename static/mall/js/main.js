(function () {
  // 数量增减
  var qtyInput = document.getElementById('qtyInput');
  document.querySelectorAll('.qty-btn').forEach(function (btn) {
    btn.addEventListener('click', function () {
      if (!qtyInput) return;
      var step = parseInt(btn.getAttribute('data-qty'), 10) || 0;
      var val = parseInt(qtyInput.value, 10) || 1;
      val = Math.min(99, Math.max(1, val + step));
      qtyInput.value = val;
    });
  });

  // 加入购物车：把当前数量带入隐藏表单后提交
  var addToCartBtn = document.getElementById('addToCartBtn');
  var addToCartForm = document.getElementById('addToCartForm');
  var cartQtyInput = document.getElementById('cartQty');
  if (addToCartBtn && addToCartForm && cartQtyInput) {
    addToCartBtn.addEventListener('click', function () {
      var qtyEl = document.getElementById('qtyInput');
      if (qtyEl) cartQtyInput.value = qtyEl.value;
      addToCartForm.submit();
    });
  }

  // 详情缩略图切换主图
  var mainImg = document.getElementById('pdMainImg');
  var thumbs = document.querySelectorAll('.pd-thumb');
  thumbs.forEach(function (thumb) {
    thumb.addEventListener('click', function () {
      var src = thumb.getAttribute('data-src');
      if (src && mainImg) mainImg.src = src;
      thumbs.forEach(function (t) { t.classList.remove('is-active'); });
      thumb.classList.add('is-active');
    });
  });

  // 支付方式选中高亮
  var payOptions = document.querySelectorAll('.pay-option');
  payOptions.forEach(function (option) {
    var radio = option.querySelector('input[type="radio"]');
    var sync = function () {
      payOptions.forEach(function (o) { o.classList.remove('is-active'); });
      if (radio && radio.checked) option.classList.add('is-active');
    };
    if (radio) {
      radio.addEventListener('change', sync);
      sync();
    }
  });

  // 提示条自动收起
  document.querySelectorAll('.alert').forEach(function (alert) {
    setTimeout(function () {
      alert.style.transition = 'opacity .3s ease';
      alert.style.opacity = '0';
      setTimeout(function () { alert.remove(); }, 320);
    }, 4000);
  });
  // 省市区三级联动
  var regionData = window.REGION_DATA || {};
  var provinceSel = document.getElementById('addrProvince');
  var citySel = document.getElementById('addrCity');
  var districtSel = document.getElementById('addrDistrict');

  function fillSelect(sel, items, placeholder) {
    sel.innerHTML = '';
    var ph = document.createElement('option');
    ph.value = '';
    ph.textContent = placeholder;
    sel.appendChild(ph);
    items.forEach(function (name) {
      var opt = document.createElement('option');
      opt.value = name;
      opt.textContent = name;
      sel.appendChild(opt);
    });
  }

  if (provinceSel && citySel && districtSel) {
    fillSelect(provinceSel, Object.keys(regionData), '请选择省份');

    provinceSel.addEventListener('change', function () {
      var cities = regionData[provinceSel.value] || {};
      var cityNames = Object.keys(cities);
      fillSelect(citySel, cityNames, '请选择城市');
      citySel.disabled = cityNames.length === 0;
      fillSelect(districtSel, [], '请选择区/县');
      districtSel.disabled = true;
    });

    citySel.addEventListener('change', function () {
      var districts = (regionData[provinceSel.value] || {})[citySel.value] || [];
      fillSelect(districtSel, districts, '请选择区/县');
      districtSel.disabled = districts.length === 0;
    });
  }

  // 结算页收货地址弹窗：确认后回填入口摘要
  var checkoutAddrModal = document.getElementById('checkoutAddrModal');
  var addrConfirmBtn = document.getElementById('addrConfirmBtn');
  var addrEntryBtn = document.getElementById('addrEntryBtn');
  var addrEntrySummary = document.getElementById('addrEntrySummary');
  function syncCheckoutAddrEntry() {
    var nameEl = document.getElementById('addrName');
    var detailEl = document.getElementById('addrDetail');
    var name = nameEl ? nameEl.value.trim() : '';
    var detail = detailEl ? detailEl.value.trim() : '';
    if (addrEntryBtn) addrEntryBtn.textContent = name ? '修改收货地址' : '填写新收货地址';
    if (addrEntrySummary) addrEntrySummary.textContent = name ? (name + (detail ? ' · ' + detail : '')) : '';
  }
  if (addrConfirmBtn) {
    addrConfirmBtn.addEventListener('click', function () {
      syncCheckoutAddrEntry();
      if (checkoutAddrModal) closeModal(checkoutAddrModal);
    });
  }
  syncCheckoutAddrEntry();
  // 验证码图片点击刷新（一次性，刷新即换）
  document.querySelectorAll('.captcha-img').forEach(function (img) {
    img.addEventListener('click', function () {
      img.src = '/captcha/?t=' + Date.now();
    });
  });
  // 邮箱验证码发送 + 60 秒倒计时
  function csrfToken() {
    var el = document.querySelector('input[name="csrfmiddlewaretoken"]');
    return el ? el.value : '';
  }

  // 通用消息弹窗
  function showMsg(text, type) {
    var modal = document.getElementById('msgModal');
    if (!modal) {
      modal = document.createElement('div');
      modal.id = 'msgModal';
      modal.className = 'msg-modal';
      modal.hidden = true;
      modal.innerHTML = '<div class="msg-modal__backdrop" data-msg-close></div>' +
        '<div class="msg-modal__card" role="alertdialog" aria-modal="true">' +
        '<p class="msg-modal__text"></p>' +
        '<button type="button" class="btn btn-primary msg-modal__ok" data-msg-close>确定</button>' +
        '</div>';
      document.body.appendChild(modal);
      modal.addEventListener('click', function (e) {
        if (e.target.closest('[data-msg-close]')) modal.hidden = true;
      });
      document.addEventListener('keydown', function (e) {
        if (e.key === 'Escape') modal.hidden = true;
      });
    }
    modal.querySelector('.msg-modal__text').textContent = text;
    modal.classList.toggle('is-error', type === 'error');
    modal.hidden = false;
  }

  document.querySelectorAll('.code-btn').forEach(function (btn) {
    var timer = null;
    btn.addEventListener('click', function () {
      var purpose = btn.getAttribute('data-purpose');
      var emailId = btn.getAttribute('data-email');
      var emailInput = emailId ? document.getElementById(emailId) : null;
      var email = emailInput ? emailInput.value.trim() : '';
      if (purpose !== 'change' && !email) {
        showMsg('请先填写邮箱地址。', 'error');
        return;
      }
      var body = new URLSearchParams({ purpose: purpose, email: email });
      btn.disabled = true;
      fetch('/accounts/email-code/', {
        method: 'POST',
        headers: { 'X-CSRFToken': csrfToken(), 'Content-Type': 'application/x-www-form-urlencoded' },
        body: body.toString()
      }).then(function (r) { return r.json(); }).then(function (data) {
        if (data.success) {
          showMsg(data.msg || '验证码已发送至邮箱。', 'success');
          var remain = 60;
          btn.textContent = remain + 's 后重发';
          timer = setInterval(function () {
            remain -= 1;
            if (remain <= 0) {
              clearInterval(timer);
              btn.disabled = false;
              btn.textContent = '获取验证码';
            } else {
              btn.textContent = remain + 's 后重发';
            }
          }, 1000);
        } else {
          btn.disabled = false;
          showMsg(data.msg || '发送失败，请稍后重试。', 'error');
        }
      }).catch(function () {
        btn.disabled = false;
        showMsg('网络异常，请稍后重试。', 'error');
      });
    });
  });

  // 密码可见性切换
  document.querySelectorAll('.pwd-toggle').forEach(function (btn) {
    btn.addEventListener('click', function () {
      var wrap = btn.closest('.pwd-wrap');
      var input = wrap.querySelector('input');
      var openIcon = btn.querySelector('.eye-open');
      var closeIcon = btn.querySelector('.eye-close');
      var revealing = input.type === 'password';
      input.type = revealing ? 'text' : 'password';
      if (revealing) {
        openIcon.setAttribute('hidden', '');
        closeIcon.removeAttribute('hidden');
      } else {
        openIcon.removeAttribute('hidden');
        closeIcon.setAttribute('hidden', '');
      }
      btn.setAttribute('aria-label', revealing ? '隐藏密码' : '显示密码');
    });
  });
  // 用户下拉菜单
  document.querySelectorAll('[data-user-menu]').forEach(function (menu) {
    var trigger = menu.querySelector('[data-user-trigger]');
    var dropdown = menu.querySelector('[data-user-dropdown]');
    trigger.addEventListener('click', function (e) {
      e.stopPropagation();
      var open = dropdown.hasAttribute('hidden');
      if (open) { dropdown.removeAttribute('hidden'); } else { dropdown.setAttribute('hidden', ''); }
      trigger.setAttribute('aria-expanded', String(open));
    });
    document.addEventListener('click', function (e) {
      if (!menu.contains(e.target)) { dropdown.setAttribute('hidden', ''); trigger.setAttribute('aria-expanded', 'false'); }
    });
    dropdown.addEventListener('click', function (e) { e.stopPropagation(); });
  });
  // 收货地址簿：编辑回填 / 清空 / 结算页选择常用地址
  function fillRegion(prov, city, dist) {
    var p = document.getElementById('addrProvince');
    var c = document.getElementById('addrCity');
    var d = document.getElementById('addrDistrict');
    if (!p) return;
    p.value = prov || '';
    p.dispatchEvent(new Event('change'));
    if (c) { c.value = city || ''; c.dispatchEvent(new Event('change')); }
    if (d) { d.value = dist || ''; }
  }

  var addrModal = document.getElementById('addrModal');
  var addrModalTitle = document.getElementById('addrModalTitle');

  function resetAddrForm() {
    var form = document.getElementById('addrForm');
    if (form) form.reset();
    document.getElementById('addrId').value = '';
    var p = document.getElementById('addrProvince');
    if (p) { p.value = ''; p.dispatchEvent(new Event('change')); }
  }

  document.querySelectorAll('[data-edit]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      var d = btn.dataset;
      document.getElementById('addrId').value = d.id || '';
      document.getElementById('addrName').value = d.name || '';
      document.getElementById('addrPhone').value = d.phone || '';
      document.getElementById('addrDetail').value = d.detail || '';
      document.getElementById('addrDefault').checked = d.default === '1';
      fillRegion(d.province, d.city, d.district);
      if (addrModalTitle) addrModalTitle.textContent = '编辑地址';
      if (addrModal) openModal(addrModal);
    });
  });

  document.querySelectorAll('[data-addr-add]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      resetAddrForm();
      if (addrModalTitle) addrModalTitle.textContent = '添加地址';
      if (addrModal) openModal(addrModal);
    });
  });

  var addrReset = document.getElementById('addrReset');
  if (addrReset) {
    addrReset.addEventListener('click', resetAddrForm);
  }

  // 个人中心导航：点击 / 滚动到对应区块自动高亮
  var accountMenu = document.querySelector('.account-menu');
  if (accountMenu) {
    var menuItems = Array.prototype.slice.call(accountMenu.querySelectorAll('.account-menu-item'));
    function activateMenuItem(item) {
      menuItems.forEach(function (it) { it.classList.remove('is-active'); });
      if (item) item.classList.add('is-active');
    }
    function itemForSection(id) {
      for (var i = 0; i < menuItems.length; i++) {
        if (menuItems[i].getAttribute('href') === '#' + id) return menuItems[i];
      }
      return null;
    }
    var clickLockUntil = 0;
    menuItems.forEach(function (item) {
      item.addEventListener('click', function () {
        activateMenuItem(item);
        clickLockUntil = Date.now() + 800;
      });
    });

    var sections = [];
    menuItems.forEach(function (it) {
      var id = (it.getAttribute('href') || '').slice(1);
      if (id) {
        var sec = document.getElementById(id);
        if (sec && sections.indexOf(sec) === -1) sections.push(sec);
      }
    });

    if ('IntersectionObserver' in window && sections.length) {
      var navObserver = new IntersectionObserver(function (entries) {
        if (Date.now() < clickLockUntil) return;
        entries.forEach(function (entry) {
          if (entry.isIntersecting) {
            var item = itemForSection(entry.target.id);
            if (item) activateMenuItem(item);
          }
        });
      }, { rootMargin: '-20% 0px -70% 0px', threshold: 0 });
      sections.forEach(function (sec) { navObserver.observe(sec); });
    }
  }

  // 弹窗卡片：打开 / 关闭 / Esc / 遮罩点击
  function openModal(modal) {
    modal.hidden = false;
    document.body.style.overflow = 'hidden';
  }
  function closeModal(modal) {
    modal.hidden = true;
    document.body.style.overflow = '';
  }
  document.querySelectorAll('[data-modal-open]').forEach(function (trigger) {
    trigger.addEventListener('click', function (e) {
      e.preventDefault();
      var modal = document.getElementById(trigger.getAttribute('data-modal-open'));
      if (modal) openModal(modal);
    });
  });
  document.querySelectorAll('[data-modal-close]').forEach(function (el) {
    el.addEventListener('click', function () {
      var modal = el.closest('.modal');
      if (modal) closeModal(modal);
    });
  });
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') {
      var open = document.querySelector('.modal:not([hidden])');
      if (open) closeModal(open);
    }
  });
  var autoModal = document.querySelector('.modal[data-open="1"]');
  if (autoModal) openModal(autoModal);

  // 取消订单：二次确认弹窗（待提交表单由详情弹窗注入）
  var pendingCancelForm = null;
  var cancelOrderNoEl = null;
  var cancelModal = document.getElementById('cancelModal');
  if (cancelModal) {
    cancelOrderNoEl = cancelModal.querySelector('#cancelOrderNo');
    var cancelConfirmBtn = cancelModal.querySelector('#cancelConfirmBtn');
    if (cancelConfirmBtn) {
      cancelConfirmBtn.addEventListener('click', function () {
        if (pendingCancelForm) pendingCancelForm.submit();
      });
    }
  }

  // 删除订单：二次确认弹窗（待提交表单由详情弹窗注入）
  var pendingDeleteForm = null;
  var deleteOrderNoEl = null;
  var deleteModal = document.getElementById('deleteModal');
  if (deleteModal) {
    deleteOrderNoEl = deleteModal.querySelector('#deleteOrderNo');
    var deleteConfirmBtn = deleteModal.querySelector('#deleteConfirmBtn');
    if (deleteConfirmBtn) {
      deleteConfirmBtn.addEventListener('click', function () {
        if (pendingDeleteForm) pendingDeleteForm.submit();
      });
    }
  }

  var currentDetailNo = null;
  var currentDetailMethod = '';
  var detailCountdown = null;
  // 订单详情弹窗：点击商品名打开；待支付显示立即支付，待支付/已支付显示取消订单
  var detailModal = document.getElementById('orderDetailModal');
  if (detailModal) {
    var detailItems = detailModal.querySelector('#detailItems');
    var detailBody = detailModal.querySelector('#detailBody');
    var detailOrderNo = detailModal.querySelector('#detailOrderNo');
    var detailCancelBtn = detailModal.querySelector('#detailCancelBtn');
    var detailPayBtn = detailModal.querySelector('#detailPayBtn');
    var detailRepurchaseBtn = detailModal.querySelector('#detailRepurchaseBtn');
    var detailDeleteBtn = detailModal.querySelector('#detailDeleteBtn');
    var detailActions = detailModal.querySelector('.detail-actions');
    detailCountdown = detailModal.querySelector('#detailCountdown');
    var detailRowForm = null;
    var detailPayForm = null;
    var detailRepurchaseForm = null;
    var detailDeleteForm = null;

    document.querySelectorAll('[data-detail-open]').forEach(function (el) {
      el.addEventListener('click', function () {
        var row = el.closest('.order-row');
        if (!row) return;
        var no = row.getAttribute('data-order-no') || '';
        var status = row.getAttribute('data-status') || '';
        currentDetailMethod = row.getAttribute('data-pay-method') || '';
        detailRowForm = row.querySelector('form[data-cancel-form]');
        detailPayForm = row.querySelector('form[data-pay-form]');
        detailRepurchaseForm = row.querySelector('form[data-repurchase-form]');
        detailDeleteForm = row.querySelector('form[data-delete-form]');
        currentDetailNo = no;
        detailOrderNo.textContent = '订单号：' + no;
        detailItems.innerHTML = '';
        var itemsClone = row.querySelector('.order-row__items');
        if (itemsClone) detailItems.appendChild(itemsClone.cloneNode(true));
        detailBody.innerHTML = '';
        var bodyClone = row.querySelector('.order-detail__body');
        if (bodyClone) detailBody.appendChild(bodyClone.cloneNode(true));
        var canPay = status === 'pending';
        var canCancel = status === 'pending' || status === 'paid';
        var canRebuy = status === 'cancelled';
        var canDelete = status === 'cancelled' || status === 'done';
        if (detailPayBtn) detailPayBtn.hidden = !canPay;
        if (detailCancelBtn) detailCancelBtn.hidden = !canCancel;
        if (detailRepurchaseBtn) detailRepurchaseBtn.hidden = !canRebuy;
        if (detailDeleteBtn) detailDeleteBtn.hidden = !canDelete;
        if (detailActions) detailActions.hidden = !(canPay || canCancel || canRebuy || canDelete);
        if (detailCountdown) {
          if (canPay) {
            var rowCd = row.querySelector('.order-countdown');
            detailCountdown.hidden = false;
            detailCountdown.textContent = rowCd ? rowCd.textContent : '';
          } else {
            detailCountdown.hidden = true;
          }
        }
        openModal(detailModal);
      });
    });

    if (detailCancelBtn) {
      detailCancelBtn.addEventListener('click', function () {
        if (!detailRowForm) return;
        pendingCancelForm = detailRowForm;
        if (cancelOrderNoEl) cancelOrderNoEl.textContent = detailOrderNo.textContent.replace('订单号：', '');
        openModal(cancelModal);
      });
    }
    if (detailPayBtn) {
      detailPayBtn.addEventListener('click', function () {
        if (!currentDetailNo) return;
        var row = document.querySelector('.order-row[data-order-no="' + currentDetailNo + '"]');
        var totalEl = row ? row.querySelector('.order-total') : null;
        var amount = totalEl ? totalEl.textContent.trim() : '';
        closeModal(detailModal);
        openAlipayPay(currentDetailNo, amount, currentDetailMethod);
      });
    }
    if (detailRepurchaseBtn) {
      detailRepurchaseBtn.addEventListener('click', function () {
        if (!detailRepurchaseForm) return;
        detailRepurchaseForm.submit();
      });
    }
    if (detailDeleteBtn) {
      detailDeleteBtn.addEventListener('click', function () {
        if (!detailDeleteForm) return;
        pendingDeleteForm = detailDeleteForm;
        if (deleteOrderNoEl) deleteOrderNoEl.textContent = detailOrderNo.textContent.replace('订单号：', '');
        openModal(deleteModal);
      });
    }
  }

  // 扫码付款弹窗：支付宝出动态码 / 微信展示静态收款码 + 轮询兜底 + 手动刷新
  var alipayModal = document.getElementById('alipayModal');
  var alipayQrImg = document.getElementById('alipayQrImg');
  var alipayQrHint = document.getElementById('alipayQrHint');
  var alipayStatus = document.getElementById('alipayStatus');
  var alipayOrderNo = document.getElementById('alipayOrderNo');
  var alipayAmount = document.getElementById('alipayAmount');
  var alipayTimer = null;
  var alipayCurrentNo = null;
  var alipayChannel = 'alipay';

  function stopAlipayPolling() {
    if (alipayTimer) { clearInterval(alipayTimer); alipayTimer = null; }
  }

  function setAlipayStatus(text, isError) {
    if (!alipayStatus) return;
    alipayStatus.textContent = text || '';
    alipayStatus.classList.toggle('is-error', !!isError);
  }

  function isWechatChannel(channel) {
    return !!channel && channel.indexOf('wechat') === 0;
  }

  function queryAlipayOnce() {
    if (!alipayCurrentNo) return;
    fetch('/pay/alipay/query/' + alipayCurrentNo + '/')
      .then(function (r) { return r.json(); })
      .then(function (data) {
        if (data.ok && data.paid) {
          alipayOnPaid(alipayCurrentNo);
        } else {
          setAlipayStatus('未检测到支付完成，请确认付款后再刷新。');
        }
      }).catch(function () {
        setAlipayStatus('查询失败，请稍后再试。', true);
      });
  }

  function startAlipayPolling(orderNo) {
    stopAlipayPolling();
    alipayTimer = setInterval(function () {
      if (!alipayModal || alipayModal.hidden) { stopAlipayPolling(); return; }
      fetch('/pay/alipay/query/' + orderNo + '/')
        .then(function (r) { return r.json(); })
        .then(function (data) {
          if (data.ok && data.paid) { alipayOnPaid(orderNo); }
        }).catch(function () {});
    }, 2000);
  }

  function alipayOnPaid(orderNo) {
    stopAlipayPolling();
    setAlipayStatus('支付成功');
    setTimeout(function () {
      // 有订单列表就原地刷新当前页状态；否则进入订单列表查看最新状态
      if (document.querySelector('.order-list')) {
        location.reload();
      } else {
        location.href = '/orders/';
      }
    }, 1200);
  }

  function normalizeChannel(ch) {
    return isWechatChannel(ch) ? 'wechat_qr' : 'alipay_qr';
  }

  function refreshSwitchState() {
    var btns = alipayModal ? alipayModal.querySelectorAll('#paySwitch .pay-switch__btn') : [];
    btns.forEach(function (b) {
      b.classList.toggle('is-active', b.getAttribute('data-channel') === alipayChannel);
    });
  }

  function resetPayQr() {
    if (alipayQrImg) { alipayQrImg.hidden = true; alipayQrImg.removeAttribute('src'); }
    if (alipayQrHint) { alipayQrHint.hidden = false; alipayQrHint.textContent = '正在生成付款码…'; }
    setAlipayStatus('');
    var payTitle = document.getElementById('alipayModalTitle');
    if (payTitle) payTitle.textContent = isWechatChannel(alipayChannel) ? '微信付款' : '支付宝付款';
    refreshSwitchState();
  }

  function renderChannel() {
    stopAlipayPolling();
    resetPayQr();

    // 微信：暂未接入商户动态下单，弹窗内展示现有静态收款码
    if (isWechatChannel(alipayChannel)) {
      var staticUrl = alipayModal ? alipayModal.getAttribute('data-wechat-qr') : '';
      if (staticUrl) {
        if (alipayQrImg) { alipayQrImg.src = staticUrl; alipayQrImg.alt = '微信收款码'; alipayQrImg.hidden = false; }
        if (alipayQrHint) { alipayQrHint.textContent = '请用微信「扫一扫」对准收款码完成付款。'; alipayQrHint.hidden = false; }
      } else {
        if (alipayQrHint) alipayQrHint.textContent = '商家微信收款码尚未上传，请联系客服获取。';
      }
      startAlipayPolling(alipayCurrentNo);
      return;
    }

    fetch('/pay/alipay/precreate/' + alipayCurrentNo + '/', {
      method: 'POST',
      headers: { 'X-CSRFToken': csrfToken(), 'Content-Type': 'application/x-www-form-urlencoded' }
    }).then(function (r) { return r.json(); }).then(function (data) {
      if (!data.ok) {
        if (alipayQrHint) alipayQrHint.hidden = true;
        setAlipayStatus(data.message || '出码失败，请稍后重试。', true);
        return;
      }
      if (alipayQrImg) { alipayQrImg.src = data.qr_data_url; alipayQrImg.hidden = false; }
      if (alipayQrHint) alipayQrHint.hidden = true;
      startAlipayPolling(alipayCurrentNo);
    }).catch(function () {
      if (alipayQrHint) alipayQrHint.hidden = true;
      setAlipayStatus('网络异常，请稍后重试。', true);
    });
  }

  function switchPayMethod(channel) {
    if (!alipayCurrentNo || channel === alipayChannel) return;
    var btns = alipayModal ? alipayModal.querySelectorAll('#paySwitch .pay-switch__btn') : [];
    btns.forEach(function (b) { b.disabled = true; });
    fetch('/pay/change-method/' + alipayCurrentNo + '/', {
      method: 'POST',
      headers: { 'X-CSRFToken': csrfToken(), 'Content-Type': 'application/x-www-form-urlencoded' },
      body: new URLSearchParams({ pay_method: channel }).toString()
    }).then(function (r) { return r.json(); }).then(function (data) {
      btns.forEach(function (b) { b.disabled = false; });
      if (!data.ok) {
        setAlipayStatus(data.message || '切换支付方式失败，请稍后再试。', true);
        return;
      }
      alipayChannel = channel;
      renderChannel();
    }).catch(function () {
      btns.forEach(function (b) { b.disabled = false; });
      setAlipayStatus('网络异常，切换失败。', true);
    });
  }

  function openAlipayPay(orderNo, amountText, channel) {
    alipayCurrentNo = orderNo;
    alipayChannel = normalizeChannel(channel);
    stopAlipayPolling();
    if (alipayOrderNo) alipayOrderNo.textContent = '订单号：' + orderNo;
    if (alipayAmount) alipayAmount.textContent = (amountText || '').replace('¥', '').trim();
    if (alipayModal) openModal(alipayModal);
    renderChannel();
  }

  if (alipayModal) {
    alipayModal.querySelectorAll('#paySwitch .pay-switch__btn').forEach(function (btn) {
      btn.addEventListener('click', function () { switchPayMethod(btn.getAttribute('data-channel')); });
    });
    alipayModal.querySelectorAll('[data-modal-close]').forEach(function (el) {
      el.addEventListener('click', stopAlipayPolling);
    });
    var alipayRefreshBtn = document.getElementById('alipayRefreshBtn');
    if (alipayRefreshBtn) {
      alipayRefreshBtn.addEventListener('click', function () {
        alipayRefreshBtn.disabled = true;
        queryAlipayOnce();
        setTimeout(function () { alipayRefreshBtn.disabled = false; }, 1200);
      });
    }
  }

  // 结算页：所选方式均 AJAX 提交建单，成功后原地弹起付款弹窗
  var checkoutForm = document.querySelector('.checkout-form');
  if (checkoutForm) {
    checkoutForm.addEventListener('submit', function (e) {
      var payRadio = checkoutForm.querySelector('input[name="pay_method"]:checked');
      var payMethod = payRadio ? payRadio.value : '';

      e.preventDefault();
      var submitBtn = checkoutForm.querySelector('.btn-buy');
      if (submitBtn) submitBtn.disabled = true;

      var body = new URLSearchParams(new FormData(checkoutForm));
      fetch(checkoutForm.action, {
        method: 'POST',
        headers: {
          'X-CSRFToken': csrfToken(),
          'X-Requested-With': 'XMLHttpRequest',
          'Content-Type': 'application/x-www-form-urlencoded'
        },
        body: body.toString()
      }).then(function (r) { return r.json(); }).then(function (data) {
        if (data.ok) {
          openAlipayPay(data.order_no, '¥' + data.total_amount, payMethod);
        } else {
          showMsg((data.errors && data.errors[0]) || '提交失败，请检查填写信息。', 'error');
          if (submitBtn) submitBtn.disabled = false;
        }
      }).catch(function () {
        showMsg('网络异常，请稍后重试。', 'error');
        if (submitBtn) submitBtn.disabled = false;
      });
    });
  }

  // 待支付订单 300s 倒计时：到点刷新页面，由后端兜底置为已取消
  var PENDING_TIMEOUT_SECONDS = 300;
  function pendingRemain(createdEpoch) {
    var now = Math.floor(Date.now() / 1000);
    return Math.max(0, PENDING_TIMEOUT_SECONDS - (now - createdEpoch));
  }
  function formatRemain(sec) {
    var m = Math.floor(sec / 60), n = sec % 60;
    return (m < 10 ? '0' : '') + m + ':' + (n < 10 ? '0' : '') + n;
  }
  var orderCountdownEls = document.querySelectorAll('.order-countdown');
  var countDownReloaded = false;
  function tickPendingCountdown() {
    orderCountdownEls.forEach(function (cd) {
      var created = parseInt(cd.getAttribute('data-created'), 10);
      if (!created) return;
      var remain = pendingRemain(created);
      cd.textContent = formatRemain(remain);
      var row = cd.closest('.order-row');
      if (detailCountdown && row && row.getAttribute('data-order-no') === currentDetailNo) {
        detailCountdown.textContent = cd.textContent;
      }
      if (remain <= 0 && !countDownReloaded) {
        countDownReloaded = true;
        location.reload();
      }
    });
  }
  tickPendingCountdown();
  setInterval(tickPendingCountdown, 1000);

  // 联系我们弹窗：AJAX 提交留言，成功后刷新历史线程
  var contactForm = document.getElementById('contactForm');
  if (contactForm) {
    var contactMsg = document.getElementById('contactFormMsg');
    var contactThreadsWrap = document.getElementById('contactThreads');

    function refreshContactThreads() {
      if (!contactThreadsWrap) return;
      fetch('/contact/', { headers: { 'X-Requested-With': 'XMLHttpRequest' } })
        .then(function (r) { return r.json(); })
        .then(function (data) { if (data.ok) contactThreadsWrap.innerHTML = data.html; })
        .catch(function () {});
    }

    contactForm.addEventListener('submit', function (e) {
      e.preventDefault();
      var submitBtn = contactForm.querySelector('button[type="submit"]');
      if (submitBtn) submitBtn.disabled = true;
      if (contactMsg) { contactMsg.textContent = ''; contactMsg.classList.remove('is-error', 'is-ok'); }
      fetch(contactForm.action, {
        method: 'POST',
        headers: {
          'X-CSRFToken': csrfToken(),
          'X-Requested-With': 'XMLHttpRequest',
          'Content-Type': 'application/x-www-form-urlencoded'
        },
        body: new URLSearchParams(new FormData(contactForm)).toString()
      }).then(function (r) { return r.json(); }).then(function (data) {
        if (submitBtn) submitBtn.disabled = false;
        if (data.ok) {
          if (contactMsg) { contactMsg.textContent = data.message || '留言已提交。'; contactMsg.classList.add('is-ok'); }
          contactForm.reset();
          refreshContactThreads();
        } else {
          if (contactMsg) { contactMsg.textContent = (data.errors && data.errors[0]) || '提交失败，请稍后重试。'; contactMsg.classList.add('is-error'); }
        }
      }).catch(function () {
        if (submitBtn) submitBtn.disabled = false;
        if (contactMsg) { contactMsg.textContent = '网络异常，请稍后重试。'; contactMsg.classList.add('is-error'); }
      });
    });
  }

  // 商品评价：星级评分选择
  var reviewStars = document.getElementById('reviewStars');
  var reviewRating = document.getElementById('reviewRating');
  if (reviewStars && reviewRating) {
    var starBtns = reviewStars.querySelectorAll('.star-btn');
    function paintStars(v) {
      starBtns.forEach(function (btn) {
        btn.classList.toggle('is-active', parseInt(btn.getAttribute('data-value'), 10) <= v);
      });
    }
    starBtns.forEach(function (btn) {
      btn.addEventListener('click', function () {
        var v = parseInt(btn.getAttribute('data-value'), 10) || 5;
        reviewRating.value = v;
        paintStars(v);
      });
    });
    paintStars(parseInt(reviewRating.value, 10) || 5);
  }

})();