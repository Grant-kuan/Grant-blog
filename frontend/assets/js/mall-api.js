/* 商城专用接口封装：复用 api.js 的 fetch/CSRF/错误约定，前缀固定 /mall/api/。
 *
 * 账号体系与博客统一：
 * - 登录 / 注册 / 重置密码走博客页面与 /api/auth/*，这里不再提供对应方法；
 * - 商城接口鉴权直接读取博客前台登录态（同域 Session），受保护接口未登录回 401 JSON；
 * - 成功信封 {ok:true, ...}，失败 {ok:false, message, errors:{字段: [提示]}}。
 */
(function (global) {
  'use strict';

  var API = global.API;
  var BASE = '/mall/api';

  function get(path) { return API.get(BASE + path); }
  function post(path, body) { return API.post(BASE + path, body); }

  var MallAPI = {
    base: BASE,

    /** 拉取 csrftoken cookie（商城自有端点，与 home 端点等价）。 */
    ensureCsrf: function () {
      return API.request(BASE + '/csrf/', { method: 'GET' }).catch(function () {
        // 拿不到 token 时仍继续：GET 不需要，POST 若缺 token 会由后端回 403
      });
    },

    // ---------------------------------------------------------- 商品 / 支付
    products: function () { return get('/products/'); },
    product: function (id) { return get('/products/' + encodeURIComponent(id) + '/'); },
    payMethods: function () { return get('/pay-methods/'); },

    // ---------------------------------------------------------- 账号（与博客统一）
    me: function () { return get('/me/'); },
    logout: function () { return post('/auth/logout/', {}); },
    /** 仅「修改密码」场景；注册 / 重置密码请走博客页面。 */
    emailCode: function (body) { return post('/auth/email-code/', body); },
    passwordChange: function (body) { return post('/auth/password/change/', body); },
    profileSave: function (body) { return post('/profile/save/', body); },

    // ---------------------------------------------------------- 购物车
    cart: function () { return get('/cart/'); },
    cartAdd: function (body) { return post('/cart/add/', body); },
    cartUpdate: function (body) { return post('/cart/update/', body); },
    cartRemove: function (body) { return post('/cart/remove/', body); },

    // ---------------------------------------------------------- 收货地址
    addresses: function () { return get('/addresses/'); },
    addressSave: function (body) { return post('/addresses/save/', body); },
    addressDefault: function (id) { return post('/addresses/' + encodeURIComponent(id) + '/default/', {}); },
    addressDelete: function (id) { return post('/addresses/' + encodeURIComponent(id) + '/delete/', {}); },

    // ---------------------------------------------------------- 订单
    orders: function () { return get('/orders/'); },
    orderCreate: function (body) { return post('/orders/create/', body); },
    orderDetail: function (orderNo) { return get('/orders/' + encodeURIComponent(orderNo) + '/'); },
    orderConfirm: function (orderNo) { return post('/orders/' + encodeURIComponent(orderNo) + '/confirm/', {}); },
    orderCancel: function (orderNo) { return post('/orders/' + encodeURIComponent(orderNo) + '/cancel/', {}); },
    orderRepurchase: function (orderNo) { return post('/orders/' + encodeURIComponent(orderNo) + '/repurchase/', {}); },
    orderDelete: function (orderNo) { return post('/orders/' + encodeURIComponent(orderNo) + '/delete/', {}); },

    // ---------------------------------------------------------- 评价 / 留言
    reviewCreate: function (productId, body) {
      return post('/products/' + encodeURIComponent(productId) + '/reviews/', body);
    },
    contactThreads: function () { return get('/contact/'); },
    contactSubmit: function (body) { return post('/contact/submit/', body); },
  };

  global.MallAPI = MallAPI;
})(window);
