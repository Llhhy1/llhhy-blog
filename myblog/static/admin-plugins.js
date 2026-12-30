/* 插件管理：启停/重载（v7.8.0 从模板内联迁出；CSRF 取 window.__ADMIN__.csrf） */
(function () {
  var msg = document.getElementById('plugin-msg');
  function show(t) { msg.textContent = t; msg.style.display = 'block'; setTimeout(function () { msg.style.display = 'none'; }, 3500); }
  document.querySelectorAll('[data-toggle]').forEach(function (b) {
    b.addEventListener('click', function () {
      var slug = b.getAttribute('data-slug');
      var enabled = b.getAttribute('data-enabled') === 'true';
      fetch('/api/plugins/' + slug + '/set-enabled', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': (window.__ADMIN__ ? window.__ADMIN__.csrf : '') },
        body: JSON.stringify({ enabled: enabled })
      }).then(function (r) { return r.json(); }).then(function (d) {
        if (d.ok) { show((enabled ? '已启用 ' : '已停用 ') + slug + '（前端槽位即时生效，路由需重启）'); setTimeout(function () { location.reload(); }, 1200); }
        else show('操作失败：' + (d.error || ''));
      }).catch(function () { show('网络错误'); });
    });
  });
  var rb = document.getElementById('reload-btn');
  if (rb) rb.addEventListener('click', function () {
    fetch('/api/plugins/reload', { method: 'POST', headers: { 'X-CSRF-Token': (window.__ADMIN__ ? window.__ADMIN__.csrf : '') } })
      .then(function (r) { return r.json(); }).then(function (d) {
        show(d.ok ? ('重载完成，已加载 ' + d.loaded + ' 个') : '重载失败');
        setTimeout(function () { location.reload(); }, 1200);
      }).catch(function () { show('网络错误'); });
  });
})();
