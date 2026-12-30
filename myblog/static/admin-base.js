/* 后台基座脚本（v7.8.0）：原 admin/base.html 内联的 5 段脚本迁出 + 内联 on* 处理器收口为 data-* 委托。
   加载顺序：本文件在 <body> 末尾同步加载（DOM 已就绪），CSP 严格模式下 script-src 只放行 'self' 与 nonce。 */
(function () {
  var b = document.body;
  window.__ADMIN__ = {
    csrf: (b && b.getAttribute('data-csrf')) || '',
    urls: {
      comments: (b && b.getAttribute('data-url-comments')) || '',
      guestbook: (b && b.getAttribute('data-url-guestbook')) || ''
    }
  };
})();

  // v2.6.5 mobile 抽屉式侧栏（兼容微信 X5：用 position:fixed 锁滚，关闭时恢复滚动位置）
  (function () {
    var btn = document.getElementById('admin-menu-btn');
    var sidebar = document.querySelector('.admin-sidebar');
    var mask = document.getElementById('admin-drawer-mask');
    if (!btn || !sidebar || !mask) return;
    var savedScroll = 0;
    function open() {
      savedScroll = window.pageYOffset || document.documentElement.scrollTop;
      sidebar.classList.add('drawer-open');
      mask.classList.add('show');
      // 兼容微信：fixed + top 负值（覆盖普通 overflow:hidden 在 X5/TBS 不生效）
      document.body.classList.add('drawer-open');
      document.body.style.position = 'fixed';
      document.body.style.top = '-' + savedScroll + 'px';
      document.body.style.left = '0';
      document.body.style.right = '0';
      document.body.style.width = '100%';
      document.body.style.overflow = 'hidden';
    }
    function close() {
      sidebar.classList.remove('drawer-open');
      mask.classList.remove('show');
      document.body.classList.remove('drawer-open');
      document.body.style.position = '';
      document.body.style.top = '';
      document.body.style.left = '';
      document.body.style.right = '';
      document.body.style.width = '';
      document.body.style.overflow = '';
      window.scrollTo(0, savedScroll);
    }
    btn.addEventListener('click', open);
    mask.addEventListener('click', close);
    sidebar.querySelectorAll('a').forEach(function (a) { a.addEventListener('click', close); });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape') close(); });
  })();
  

  (function () {
    var banner = document.getElementById('update-banner');
    var msg = document.getElementById('update-msg');
    var yes = document.getElementById('update-yes');
    var no = document.getElementById('update-no');
    if (!banner) return;
    var polling = false;
    function show(text, withBtns) {
      msg.textContent = text;
      yes.style.display = withBtns ? '' : 'none';
      no.style.display = withBtns ? '' : 'none';
      banner.style.display = 'block';
    }
    function hide() { banner.style.display = 'none'; }
    function checkVersion(manual) {
      fetch('/api/version/check', { headers: { Accept: 'application/json' } })
        .then(function (r) { return r.json(); })
        .then(function (d) {
          if (d.update_available) {
            show('发现新版本 ' + d.latest + '（当前 ' + d.current + '），是否立即在线更新？（将自动备份数据库并重启）', true);
          } else if (manual) {
            show('✅ 当前已是最新版本 ' + (d.current || '') + '，无需更新', false);
            setTimeout(hide, 2500);
          } else if (d.latest && polling === false) {
            hide();
          }
        }).catch(function () {
          if (manual) { show('⚠️ 检查失败：无法连接 GitHub，请稍后再试', false); setTimeout(hide, 2500); }
        });
    }
    // 点击「检查更新」：后台直接判断，不再跳转 GitHub
    window.manualCheck = function () { checkVersion(true); };
    yes.addEventListener('click', function () {
      yes.disabled = true;
      show('正在触发更新，请稍候…', false);
      fetch('/api/version/update', { method: 'POST', headers: { Accept: 'application/json', 'X-CSRF-Token': (window.__ADMIN__ ? window.__ADMIN__.csrf : '') } })
        .then(function (r) { return r.json().then(function (d) { return { ok: r.ok, d: d }; }); })
        .then(function (res) {
          if (!res.ok) { yes.disabled = false; show('更新触发失败：' + (res.d.error || ''), true); return; }
          show('🔄 后台正在更新…（自动备份→覆盖→重启，请勿关闭本页）', false);
          polling = true;
          pollStatus();
        })
        .catch(function () { yes.disabled = false; show('网络错误，请重试', true); });
    });
    no.addEventListener('click', function () { hide(); });
    function pollStatus() {
      fetch('/api/version/status', { headers: { Accept: 'application/json' } })
        .then(function (r) { return r.json(); })
        .then(function (s) {
          if (s.status === 'done') {
            show('✅ 更新完成（' + (s.version || '') + '），请刷新页面！', false);
            setTimeout(function () { location.reload(); }, 2500);
          } else if (s.status === 'failed' || s.status === 'partial') {
            show('⚠️ 更新未完全成功：' + (s.message || '') + '。请查看宝塔日志，或手动上传更新。', false);
            polling = false;
          } else if (s.status === 'idle' || s.status === '') {
            // 脚本可能刚开始写状态文件，稍等再查
            setTimeout(pollStatus, 2000);
          } else {
            show('🔄 ' + (s.message || '更新中…'), false);
            setTimeout(pollStatus, 2500);
          }
        }).catch(function () { setTimeout(pollStatus, 3000); });
    }
    // 页面加载后检测一次；若已有更新在进行（刷新页面场景），直接进入轮询
    fetch('/api/version/status', { headers: { Accept: 'application/json' } })
      .then(function (r) { return r.json(); })
      .then(function (s) {
        if (['started','downloading','backing_up','deploying','restarting'].indexOf(s.status) >= 0) {
          show('🔄 更新正在进行中：' + (s.message || '…'), false);
          polling = true;
          pollStatus();
        } else {
          setTimeout(checkVersion, 1200);
        }
      }).catch(function () { setTimeout(checkVersion, 1200); });
  })();
  

  /* v3.17.9：全局健壮复制（三层兜底：Clipboard API → execCommand → 手动提示）。
     后台各页的「一键复制」按钮统一调用 window.__copyText(text)，解决 http/微信/权限被拒环境下复制失效。 */
  window.__copyText = async function (text) {
    var s = (text == null) ? "" : String(text);
    if (!s) return false;
    try {
      if (navigator.clipboard && window.isSecureContext) {
        await navigator.clipboard.writeText(s);
        return true;
      }
    } catch (e) { /* 继续兜底 */ }
    try {
      var ta = document.createElement("textarea");
      ta.value = s;
      ta.setAttribute("readonly", "");
      ta.style.cssText = "position:fixed;top:-2000px;left:0;opacity:0;";
      document.body.appendChild(ta);
      ta.select();
      ta.setSelectionRange(0, s.length);
      var ok = document.execCommand("copy");
      document.body.removeChild(ta);
      if (ok) return true;
    } catch (e) { /* 继续兜底 */ }
    try { window.prompt("自动复制被浏览器拦截，请手动复制（Ctrl/Cmd+C）：", s); } catch (e) { /* ignore */ }
    return false;
  };

  /* v3.17.11：后台侧栏滚动位置记忆——点击菜单跳转后不再回到最顶部。
     sessionStorage 在同标签页跨页面跳转时保留，正好适配后台的传统多页导航。 */
  (function () {
    var nav = document.querySelector('.side-nav');
    if (!nav) return;
    var KEY = 'admin_side_nav_scroll';
    try {
      var saved = sessionStorage.getItem(KEY);
      if (saved !== null) nav.scrollTop = parseInt(saved, 10) || 0;
    } catch (e) { /* sessionStorage 不可用时忽略 */ }
    // 首次进入（无记忆或位置为 0）时，把当前激活菜单滚入视野，避免「要自己找当前在哪」
    if (window.innerWidth > 1100 && !nav.scrollTop) {
      var act = nav.querySelector('a.active');
      if (act && act.scrollIntoView) {
        try { act.scrollIntoView({ block: 'nearest' }); } catch (e) { /* ignore */ }
      }
    }
    var t = null;
    nav.addEventListener('scroll', function () {
      if (t) return;
      t = setTimeout(function () {
        t = null;
        try { sessionStorage.setItem(KEY, String(Math.round(nav.scrollTop))); } catch (e) { /* ignore */ }
      }, 120);
    });
  })();
  

  /* v5.14.0 待审角标实时化（SSE）。
     后台是服务端渲染的整页应用：原先「新评论来了」只能靠用户手动刷新页面才看得到。
     这里订阅 /api/realtime/stream 的 pending 事件（只有管理员能收到），把侧栏角标
     就地更新 —— 不重载页面，不打断正在编辑的表单。
     连不上（EventSource 不存在 / 名额已满回 503）就静默放弃：下次刷新页面照旧有角标，
     后台不该为了「锦上添花的实时性」制造任何报错。 */
  (function () {
    if (!window.EventSource) return;
    var TARGETS = [
      { href: window.__ADMIN__.urls.comments, key: 'comments' },
      { href: window.__ADMIN__.urls.guestbook, key: 'guestbook' }
    ];

    function setBadge(href, n) {
      var links = document.querySelectorAll('.side-nav a[href="' + href + '"], .side-nav a[href="' + href + '/"]');
      if (!links.length) return;
      var a = links[0];
      var badge = a.querySelector('.nav-badge');
      if (n > 0) {
        if (!badge) {
          badge = document.createElement('span');
          badge.className = 'nav-badge';
          a.appendChild(badge);
        }
        badge.textContent = String(n);
      } else if (badge) {
        badge.parentNode.removeChild(badge);
      }
    }

    var es;
    try {
      es = new EventSource('/api/realtime/stream', { withCredentials: true });
    } catch (e) {
      return;
    }
    es.addEventListener('pending', function (ev) {
      var d;
      try { d = JSON.parse(ev.data); } catch (e) { return; }
      TARGETS.forEach(function (t) {
        if (typeof d[t.key] === 'number') setBadge(t.href, d[t.key]);
      });
    });
    /* 失败计数**有界**，不让浏览器无限重连：
       503 等非 200 响应，浏览器会把连接置 CLOSED、只触发一次 error、不再重连；
       CONNECTING 状态的网络抖动则由浏览器自动重连。这里数的是连续 error ——
       连续 3 次才主动 close，角标退回「刷新页面才更新」的老行为，不打扰任何人；
       中途只要收到 ready 或 pending 就把计数清零，短暂抖动不会累积成永久放弃。 */
    var fails = 0;
    es.onerror = function () {
      fails += 1;
      if (fails >= 3) { try { es.close(); } catch (e) { /* ignore */ } }
    };
    es.addEventListener('ready', function () { fails = 0; });
    es.addEventListener('pending', function () { fails = 0; });
    window.addEventListener('pagehide', function () { try { es.close(); } catch (e) { /* ignore */ } });
  })();
  

    /* v7.7.0：为所有 .admin-table 的单元格自动补 data-label（取同列 <th> 文本）。
       手机端卡片化依赖 td[data-label]::before 显示字段名，无需逐模板手写。 */
    (function () {
      function stamp() {
        var tables = document.querySelectorAll('table.admin-table');
        Array.prototype.forEach.call(tables, function (tb) {
          var ths = tb.querySelectorAll('thead th');
          if (!ths.length) return;
          var labels = [];
          Array.prototype.forEach.call(ths, function (th) {
            labels.push((th.textContent || '').replace(/\s+/g, ' ').trim());
          });
          Array.prototype.forEach.call(tb.querySelectorAll('tbody tr'), function (tr) {
            var cells = tr.querySelectorAll('td');
            Array.prototype.forEach.call(cells, function (td, i) {
              if (!td.hasAttribute('data-label') && labels[i]) td.setAttribute('data-label', labels[i]);
            });
          });
        });
      }
      if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', stamp);
      else stamp();
    })();
  

/* ==== v7.8.0 内联 on* 处理器统一收口（data-* 委托）========================= */
(function () {
  /* 编辑行展开/收起（原 announcements / categories / series / links 各自内联） */
  document.addEventListener('click', function (e) {
    var btn = e.target.closest ? e.target.closest('[data-edit-row]') : null;
    if (!btn) return;
    var row = document.getElementById(btn.getAttribute('data-edit-row'));
    if (!row) return;
    var open = row.style.display === 'none';
    row.style.display = open ? '' : 'none';
    if (btn.hasAttribute('aria-expanded')) {
      btn.setAttribute('aria-expanded', open ? 'true' : 'false');
      btn.classList.toggle('primary', open);
    }
  });

  /* data-confirm：表单提交 / 按钮点击前二次确认（替代 onsubmit/onclick="return confirm()"） */
  document.addEventListener('submit', function (e) {
    var f = e.target.closest ? e.target.closest('form[data-confirm]') : null;
    if (!f) return;
    var msg = (f.getAttribute('data-confirm') || '').replace(/\\n/g, '\n');
    if (!window.confirm(msg)) {
      e.preventDefault();
      e.stopImmediatePropagation();
    }
  }, true);
  document.addEventListener('click', function (e) {
    var el = e.target.closest ? e.target.closest('[data-confirm]') : null;
    if (!el || el.tagName === 'FORM') return;
    var msg = (el.getAttribute('data-confirm') || '').replace(/\\n/g, '\n');
    if (!window.confirm(msg)) {
      e.preventDefault();
      e.stopImmediatePropagation();
    }
  }, true);

  /* data-autosubmit：下拉变更即提交所属表单（替代 onchange="this.form.submit()"） */
  document.addEventListener('change', function (e) {
    var el = e.target.closest ? e.target.closest('[data-autosubmit]') : null;
    if (el && el.form) el.form.submit();
  });

  /* data-copy-target：点击复制指定元素文本并给按钮临时反馈（替代内联 IIFE） */
  document.addEventListener('click', function (e) {
    var btn = e.target.closest ? e.target.closest('[data-copy-target]') : null;
    if (!btn) return;
    var t = document.getElementById(btn.getAttribute('data-copy-target'));
    if (!t) return;
    window.__copyText(t.textContent.trim()).then(function (ok) {
      if (!ok) return;
      var old = btn.textContent;
      btn.textContent = '已复制';
      setTimeout(function () { btn.textContent = old; }, 1500);
    });
  });


  /* 侧栏版本号点击 = 手动检查更新（原内联 onclick="manualCheck();return false;"） */
  document.addEventListener('click', function (e) {
    var a = e.target.closest ? e.target.closest('#side-version-link') : null;
    if (!a) return;
    e.preventDefault();
    if (typeof window.manualCheck === 'function') window.manualCheck();
  });

  /* data-prompt-password：提交前弹窗输入新密码并写入 new_password 字段（用户管理重置密码） */
  document.addEventListener('submit', function (e) {
    var f = e.target.closest ? e.target.closest('form[data-prompt-password]') : null;
    if (!f) return;
    var p = window.prompt('输入该用户的新密码（至少 8 位）：');
    if (!p || p.length < 8) {
      window.alert('密码无效');
      e.preventDefault();
      return;
    }
    var field = f.querySelector('input[name="new_password"]');
    if (!field) { e.preventDefault(); return; }
    field.value = p;
  }, true);
})();
