/* 主题中心：站点形象 / 换主题 / 工坊 / 预览 / 导入导出（v7.8.0 从模板内联迁出；csrf 与当前配色由 #page-data JSON 块传入） */
(function () {
  var DATA = JSON.parse(document.getElementById('page-data').textContent || '{}');
var csrf = DATA.csrf || '';
  var currentName = document.getElementById('tcCurrentName');
  var currentSw = document.getElementById('tcCurrentSwatches');
  var jsonEl = document.getElementById('tcJson');
  var msg = document.getElementById('tcMsg');

  function showMsg(text, ok) {
    if (!msg) return;
    msg.textContent = text;
    msg.style.color = ok ? 'var(--success,#188038)' : 'var(--danger,#e5484d)';
    setTimeout(function () { msg.textContent = ''; }, 4000);
  }

  function applyAxios(body) {
    return fetch('/api/theme', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrf },
      body: JSON.stringify(body)
    }).then(function (r) { return r.json().then(function (d) { return { ok: r.ok, d: d }; }); });
  }

  function refreshCurrent(theme, displayName) {
    currentName.textContent = displayName || theme.pack_id || 'custom';
    currentSw.innerHTML = '';
    ['accent','bg','surface','text','border'].forEach(function (k) {
      var s = document.createElement('span');
      s.className = 'tc-sw';
      s.style.background = (theme.light && theme.light[k]) || '#ccc';
      s.title = k;
      currentSw.appendChild(s);
    });
    jsonEl.value = JSON.stringify({ light: theme.light, dark: theme.dark }, null, 2);
  }

  // 初始填充导出框（当前主题）
  jsonEl.value = JSON.stringify({ light: DATA.current_light, dark: DATA.current_dark }, null, 2);

  // ---------- v7.6.0 站点形象：头像上传 / 媒体库选 / 清除 ----------
  var logoInput = document.getElementById('siteLogo');
  var logoImg = document.getElementById('logoImg');
  var logoFallback = document.getElementById('logoFallback');
  var logoMsg = document.getElementById('logoMsg');
  var logoLib = document.getElementById('logoLib');
  var logoFile = document.getElementById('logoFile');

  function showLogoMsg(text, ok) {
    if (!logoMsg) return;
    logoMsg.textContent = text;
    logoMsg.style.color = ok ? 'var(--success,#188038)' : 'var(--danger,#e5484d)';
    setTimeout(function () { logoMsg.textContent = ''; }, 4500);
  }
  function renderLogo(url) {
    if (url) { logoImg.src = url; logoImg.hidden = false; logoFallback.hidden = true; }
    else { logoImg.removeAttribute('src'); logoImg.hidden = true; logoFallback.hidden = false; }
  }
  document.getElementById('logoPick').addEventListener('click', function () { logoFile.click(); });
  logoFile.addEventListener('change', function () {
    if (!logoFile.files || !logoFile.files[0]) return;
    uploadImage(logoFile.files[0], function (url) {
      logoInput.value = url;
      renderLogo(url);
      showLogoMsg('头像已上传，记得点「保存站点形象」', true);
    }, showLogoMsg);
    logoFile.value = '';
  });
  document.getElementById('logoLibBtn').addEventListener('click', function () { logoLib.hidden = false; });
  document.getElementById('logoLibClose').addEventListener('click', function () { logoLib.hidden = true; });
  Array.prototype.forEach.call(document.querySelectorAll('[data-logo-url]'), function (it) {
    it.addEventListener('click', function () {
      var url = it.getAttribute('data-logo-url') || '';
      logoInput.value = url;
      renderLogo(url);
      logoLib.hidden = true;
      showLogoMsg('已从媒体库选头像，记得点「保存站点形象」', true);
    });
  });
  document.getElementById('logoClear').addEventListener('click', function () {
    logoInput.value = '';
    renderLogo('');
    showLogoMsg('已清除头像，保存后生效', true);
  });

  // ---------- v4.5.0 首页壁纸 ----------
  var wp = { enabled: false, light: '', dark: '', overlay: 0.35 };
  var wpEnabled = document.getElementById('wpEnabled');
  var wpOverlay = document.getElementById('wpOverlay');
  var wpOverlayVal = document.getElementById('wpOverlayVal');
  var wpMsg = document.getElementById('wpMsg');
  var wpLib = document.getElementById('wpLib');
  var wpLibClose = document.getElementById('wpLibClose');
  var wpLibTitle = document.getElementById('wpLibTitle');
  var wpLibTarget = 'light';

  function renderWp() {
    ['light', 'dark'].forEach(function (k) {
      var img = document.getElementById('wpPrev' + k[0].toUpperCase() + k.slice(1));
      if (img) {
        if (wp[k]) { img.src = wp[k]; img.classList.add('has'); }
        else { img.removeAttribute('src'); img.classList.remove('has'); }
      }
    });
    wpEnabled.checked = !!wp.enabled;
    wpOverlay.value = String(wp.overlay);
    wpOverlayVal.textContent = Number(wp.overlay).toFixed(2);
  }

  function showWpMsg(text, ok) {
    wpMsg.textContent = text;
    wpMsg.style.color = ok ? 'var(--success,#188038)' : 'var(--danger,#e5484d)';
    setTimeout(function () { wpMsg.textContent = ''; }, 4000);
  }

  function uploadImage(file, cb, onErr) {
    var fd = new FormData();
    fd.append('file', file);
    fetch('/admin/upload', {
      method: 'POST',
      headers: { 'X-CSRF-Token': csrf },
      body: fd
    }).then(function (r) {
      return r.json().then(function (d) { return { ok: r.ok, d: d }; });
    }).then(function (res) {
      if (res.ok && res.d && res.d.url) cb(res.d.url);
      else (onErr || showWpMsg)((res.d && res.d.error) || '上传失败', false);
    }).catch(function () { (onErr || showWpMsg)('上传失败：网络错误', false); });
  }

  Array.prototype.forEach.call(document.querySelectorAll('[data-wppick]'), function (btn) {
    btn.addEventListener('click', function () {
      var kind = btn.getAttribute('data-wppick');
      document.getElementById('wpFile' + kind[0].toUpperCase() + kind.slice(1)).click();
    });
  });
  Array.prototype.forEach.call(document.querySelectorAll('[data-wpclear]'), function (btn) {
    btn.addEventListener('click', function () {
      wp[btn.getAttribute('data-wpclear')] = '';
      renderWp();
    });
  });
  Array.prototype.forEach.call(document.querySelectorAll('[data-wplib]'), function (btn) {
    btn.addEventListener('click', function () {
      wpLibTarget = btn.getAttribute('data-wplib');
      wpLibTitle.textContent = '从媒体库选择（' +
        (wpLibTarget === 'dark' ? '暗色模式' : '亮色模式') + '壁纸）';
      wpLib.hidden = false;
    });
  });
  if (wpLibClose) {
    wpLibClose.addEventListener('click', function () { wpLib.hidden = true; });
  }
  Array.prototype.forEach.call(document.querySelectorAll('#wpLib .wp-lib-item'), function (it) {
    it.addEventListener('click', function () {
      wp[wpLibTarget] = it.getAttribute('data-url');
      renderWp();
      wpLib.hidden = true;
      showWpMsg('已从媒体库选择，记得点「保存壁纸设置」', true);
    });
  });
  ['light', 'dark'].forEach(function (kind) {
    var el = document.getElementById('wpFile' + kind[0].toUpperCase() + kind.slice(1));
    if (!el) return;
    el.addEventListener('change', function () {
      if (!el.files || !el.files[0]) return;
      uploadImage(el.files[0], function (url) {
        wp[kind] = url;
        renderWp();
        showWpMsg('图片已上传，记得点「保存壁纸设置」', true);
      });
      el.value = '';
    });
  });
  wpOverlay.addEventListener('input', function () {
    wp.overlay = Number(wpOverlay.value);
    wpOverlayVal.textContent = wp.overlay.toFixed(2);
  });
  wpEnabled.addEventListener('change', function () { wp.enabled = wpEnabled.checked; });
  document.getElementById('wpSaveBtn').addEventListener('click', function () {
    applyAxios({ wallpaper: {
      enabled: wpEnabled.checked, light: wp.light, dark: wp.dark,
      overlay: Number(wpOverlay.value)
    }}).then(function (res) {
      if (res.ok) {
        wp = res.d.wallpaper;
        renderWp();
        showWpMsg('壁纸设置已保存', true);
      } else {
        showWpMsg(res.d.error || '保存失败', false);
      }
    }).catch(function () { showWpMsg('保存失败：网络错误', false); });
  });

  // 初始壁纸配置
  fetch('/api/theme').then(function (r) { return r.json(); }).then(function (d) {
    if (d.wallpaper) { wp = d.wallpaper; renderWp(); }
  }).catch(function () {});

  // ---------- v5.5.0 主题工坊 / 我的主题库 ----------
  var LIB = { builtins: [], items: [], active_id: '', prev: null, limits: {} };
  var EDIT = null, EDIT_ID = '', EDIT_ORIGIN = '', EDIT_OVERWRITE = '', currentBaseId = '';
  var wsBase = document.getElementById('wsBase');
  var wsFields = document.getElementById('wsFields');
  var wsMsg = document.getElementById('wsMsg');
  var marketMsg = document.getElementById('tcMarketMsg');
  var marketGrid = document.getElementById('tcMarketGrid');
  var wsFrame = document.getElementById('wsFrame');
  var previewUrl = document.getElementById('wsPreviewUrl');
  var rollbackBtn = document.getElementById('tcRollbackBtn');
  var NUM_PATHS = ['layout.columns', 'layout.content_max', 'layout.gap'];

  function postJson(url, body) {
    return fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrf },
      body: JSON.stringify(body)
    }).then(function (r) { return r.json().then(function (d) { return { ok: r.ok, d: d }; }); });
  }
  function showWs(text, ok, box) {
    var t = box || wsMsg;
    t.textContent = text;
    t.style.color = ok ? 'var(--success,#188038)' : 'var(--danger,#e5484d)';
    setTimeout(function () { t.textContent = ''; }, 4500);
  }
  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text !== undefined && text !== null) n.textContent = text;
    return n;
  }
  function clone(o) { return JSON.parse(JSON.stringify(o)); }
  function getPath(o, p) {
    var cur = o, parts = p.split('.');
    for (var i = 0; i < parts.length; i++) {
      if (!cur || typeof cur !== 'object') return '';
      cur = cur[parts[i]];
    }
    return cur === undefined || cur === null ? '' : cur;
  }
  function setPath(o, p, v) {
    var cur = o, parts = p.split('.');
    for (var i = 0; i < parts.length - 1; i++) {
      if (!cur[parts[i]] || typeof cur[parts[i]] !== 'object') cur[parts[i]] = {};
      cur = cur[parts[i]];
    }
    var last = parts[parts.length - 1];
    if (NUM_PATHS.indexOf(p) >= 0) {
      var n = parseInt(v, 10);
      cur[last] = isNaN(n) ? 0 : n;
    } else { cur[last] = v; }
  }

  // 字段表：编辑器刻意只暴露「声明式数据」，没有任意 CSS 输入框。
  // 想写高级样式请用站点设置的 custom_css（同一信任级别），这也让导入包
  // 「禁用 css」不会砍掉正常功能。
  var GROUPS = [
    { t: '基本信息', open: true, f: [
      ['name', '主题名称', 'text'], ['en', '英文名', 'text'], ['desc', '一句话简介', 'text']
    ]},
    { t: '全站配色（亮色 token）', open: true, f: [
      ['tokens.light.accent', '主色', 'color'], ['tokens.light.bg', '页面底色', 'color'],
      ['tokens.light.surface', '卡片面', 'color'], ['tokens.light.text', '正文色', 'color'],
      ['tokens.light.border', '描边', 'color']
    ]},
    { t: '章节配色（明暗分章）', open: false, f: [
      ['palette.ink', '墨底', 'color'], ['palette.ink_card', '墨卡片', 'color'],
      ['palette.ink_line', '墨描边', 'color'], ['palette.ink_fg', '墨底正文', 'color'],
      ['palette.ink_muted', '墨底副文', 'color'], ['palette.paper', '纸底', 'color'],
      ['palette.paper_card', '纸卡片', 'color'], ['palette.paper_line', '纸描边', 'color'],
      ['palette.paper_fg', '纸底正文', 'color'], ['palette.paper_muted', '纸底副文', 'color'],
      ['palette.seal', '朱砂印记', 'color'], ['palette.watermark', '水印字', 'color'],
      ['palette.thumb', '缩略底色', 'color']
    ]},
    { t: '版面与动效', open: true, f: [
      ['layout.mode', '布局', 'select', [['classic', '经典'], ['chapter', '章回'], ['dream', '梦屿']]],
      ['layout.card', '卡片形态', 'select', [['col', '竖卡'], ['row', '横卡']]],
      ['layout.frame', '外框', 'select', [['normal', '常规'], ['wide', '宽框'], ['frameless', '无框']]],
      ['layout.sidebar', '侧栏', 'select', [['auto', '跟随插件'], ['show', '显示'], ['hide', '隐藏']]],
      ['layout.hero', '首屏依赖', 'select', [['required', '必需'], ['optional', '可选'], ['none', '无']]],
      ['layout.columns', '卡片列数', 'select', [['1', '1 列'], ['2', '2 列'], ['3', '3 列'], ['4', '4 列']]],
      ['layout.content_max', '内容最大宽（px）', 'int'],
      ['layout.gap', '卡片间距（px）', 'int'],
      ['background.mode', '背景', 'select', [['flat', '通篇'], ['chapter', '明暗分章']]],
      ['motion.level', '动效档', 'select', [['off', '关闭'], ['subtle', '轻'], ['full', '明显']]]
    ]},
    { t: '栏目文案', open: false, f: [
      ['labels.eyebrow', '英文小标', 'text'], ['labels.volume', '卷名', 'text'],
      ['labels.volume_en', '卷英文名', 'text'], ['labels.categories_title', '分卷标题', 'text'],
      ['labels.watermark', '水印字', 'text'], ['labels.hero_badge', '卷首胶囊', 'text'],
      ['labels.seal', '印记', 'text']
    ]}
  ];

  function buildForm() {
    wsFields.textContent = '';
    GROUPS.forEach(function (g) {
      var box = el('details', 'tc-group');
      if (g.open) box.open = true;
      box.appendChild(el('summary', null, g.t));
      g.f.forEach(function (f) {
        var path = f[0], label = f[1], type = f[2];
        var row = el('label', 'tc-f');
        row.appendChild(el('span', null, label));
        if (type === 'select') {
          var sel = el('select');
          sel.setAttribute('data-path', path);
          f[3].forEach(function (op) {
            var o = el('option', null, op[1]); o.value = op[0]; sel.appendChild(o);
          });
          row.appendChild(sel);
        } else if (type === 'color') {
          var wrap = el('span', 'tc-color');
          var pick = el('input'); pick.type = 'color';
          pick.setAttribute('data-color-for', path);
          var txt = el('input'); txt.type = 'text'; txt.className = 'tc-hex';
          txt.setAttribute('data-path', path);
          wrap.appendChild(pick); wrap.appendChild(txt);
          row.appendChild(wrap);
        } else {
          var inp = el('input'); inp.type = type === 'int' ? 'number' : 'text';
          if (type === 'int') inp.min = '1';
          inp.setAttribute('data-path', path);
          row.appendChild(inp);
        }
        box.appendChild(row);
      });
      wsFields.appendChild(box);
    });
    wsFields.addEventListener('input', onFieldInput);
    wsFields.addEventListener('change', onFieldInput);
  }

  function syncForm() {
    if (!EDIT) return;
    Array.prototype.forEach.call(wsFields.querySelectorAll('[data-path]'), function (n) {
      n.value = String(getPath(EDIT, n.getAttribute('data-path')));
    });
    Array.prototype.forEach.call(wsFields.querySelectorAll('[data-color-for]'), function (n) {
      var v = String(getPath(EDIT, n.getAttribute('data-color-for')));
      if (/^#[0-9a-fA-F]{6}$/.test(v)) n.value = v;
    });
  }

  function onFieldInput(e) {
    if (!EDIT) return;
    var t = e.target;
    var cp = t.getAttribute && t.getAttribute('data-color-for');
    var path = cp || (t.getAttribute && t.getAttribute('data-path'));
    if (!path) return;
    setPath(EDIT, path, t.value);
    if (cp) {
      var txt = wsFields.querySelector('[data-path="' + cp + '"]');
      if (txt) txt.value = t.value;
    } else {
      var pick = wsFields.querySelector('[data-color-for="' + path + '"]');
      if (pick && /^#[0-9a-fA-F]{6}$/.test(t.value)) pick.value = t.value;
    }
  }

  function previewSrc() {
    var u = (previewUrl.value || '/').trim();
    if (u.charAt(0) !== '/' && !/^https?:\/\//i.test(u)) u = '/' + u;
    return u + (u.indexOf('?') >= 0 ? '&' : '?') + 'tc_preview=1';
  }
  function reloadFrame() { wsFrame.src = previewSrc(); }

  function findBundle(id) {
    var hit = null;
    LIB.builtins.forEach(function (b) { if (b.id === id) hit = b; });
    LIB.items.forEach(function (it) { if (it.id === id) hit = it.bundle; });
    return hit;
  }
  function loadEdit(id, origin, silent) {
    var b = findBundle(id);
    if (!b) { showWs('找不到该主题', false); return; }
    var real = origin || 'builtin';
    if (real === 'auto') {
      real = 'builtin';
      LIB.items.forEach(function (it) { if (it.id === id) real = it.origin; });
    }
    EDIT = clone(b);
    EDIT_ID = id;
    EDIT_ORIGIN = real;
    EDIT_OVERWRITE = (real === 'own') ? id : '';
    currentBaseId = id;
    syncForm();
    if (wsBase.value !== id) wsBase.value = id;
    if (!silent) {
      showWs('已载入「' + EDIT.name + '」；' +
        (EDIT_OVERWRITE ? '保存会覆盖这套主题' : '保存会另存为一套新主题'), true);
      var adv = document.getElementById('tc-adv');
      if (adv && !adv.open) adv.open = true;
      document.getElementById('tcWs').scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  }

  function renderBaseOptions() {
    var cur = currentBaseId;
    wsBase.textContent = '';
    var g1 = el('optgroup'); g1.label = '内置主题包（只读，保存会另存）';
    LIB.builtins.forEach(function (b) {
      var o = el('option', null, b.name); o.value = b.id; g1.appendChild(o);
    });
    wsBase.appendChild(g1);
    if (LIB.items.length) {
      var g2 = el('optgroup'); g2.label = '我的主题库';
      LIB.items.forEach(function (it) {
        var o = el('option', null, it.name + (it.origin === 'imported' ? '（导入）' : ''));
        o.value = it.id; g2.appendChild(o);
      });
      wsBase.appendChild(g2);
    }
    if (cur && findBundle(cur)) wsBase.value = cur;
    else if (LIB.builtins.length) wsBase.value = LIB.builtins[0].id;
  }

  function updatePrev() {
    var p = LIB.prev;
    document.getElementById('tcPrevLabel').textContent = p
      ? ('上一套外观：' + p.label + '（' + p.at + '）') : '上一套外观：暂无';
    rollbackBtn.disabled = !p;
  }

  function downloadJson(obj, filename) {
    var blob = new Blob([JSON.stringify(obj, null, 2)], { type: 'application/json' });
    var a = el('a'); a.href = URL.createObjectURL(blob); a.download = filename;
    document.body.appendChild(a); a.click();
    setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
  }

  function marketCard(it, kind, bundle) {
    var card = el('div', 'tc-card');
    var prev = el('div', 'tc-prev');
    var light = (bundle.tokens && bundle.tokens.light) || {};
    var pal = bundle.palette || {};
    // 卡片缩略图要用具体样式属性上色，**不能写 CSS 变量**：后台 admin 的配色
    // 单一真相源是 myblog/static/tokens.css，一旦在这里以变量方式注入颜色，
    // 就等于把前台主题注入带进后台，对比度守卫的口径都会失效。
    prev.style.backgroundColor = pal.ink || light.bg || '#f7f8fa';
    var bar = el('div', 'tc-prev-bar');
    var dot = el('span', 'tc-dot');
    dot.style.backgroundColor = light.accent || '#196ddd';
    bar.appendChild(dot);
    var ttl = el('span', 'tc-prev-title', it.name);
    ttl.style.color = pal.ink_fg || light.text || '#2c2c2c';
    bar.appendChild(ttl);
    prev.appendChild(bar);
    var mock = el('div', 'tc-prev-card');
    mock.style.backgroundColor = pal.ink_card || light.surface || '#fff';
    mock.style.borderColor = pal.ink_line || light.border || '#ececec';
    var h = el('div', 'tc-prev-h');
    h.style.backgroundColor = pal.ink_fg || light.text || '#2c2c2c';
    mock.appendChild(h);
    var lineColor = pal.ink_muted || '#b9c2bc';
    var l1 = el('div', 'tc-prev-line'); l1.style.backgroundColor = lineColor;
    var l2 = el('div', 'tc-prev-line short'); l2.style.backgroundColor = lineColor;
    mock.appendChild(l1); mock.appendChild(l2);
    prev.appendChild(mock);
    card.appendChild(prev);

    var meta = el('div', 'tc-meta');
    meta.appendChild(el('strong', null, it.name));
    var sub = kind === 'builtin' ? '内置只读 · ' + (bundle.layout || {}).mode
      : (it.origin === 'imported' ? '第三方导入 · CSS 已禁用' : '我创建的') +
        ' · ' + (bundle.layout || {}).mode;
    meta.appendChild(el('span', 'tc-en', sub));
    meta.appendChild(el('p', 'tc-desc', bundle.desc || ''));
    var tags = el('div', 'tc-tags');
    (bundle.tags || []).forEach(function (t) { tags.appendChild(el('span', 'tc-tag', t)); });
    meta.appendChild(tags);

    var btns = el('div', 'tc-card-btns');
    var bid = kind === 'builtin' ? it.id : 'lib:' + it.id;
    var bApply = el('button', 'btn', LIB.active_id === bid ? '重新应用' : '应用');
    bApply.type = 'button';
    bApply.addEventListener('click', function () { applyById(bid); });
    btns.appendChild(bApply);
    var bEdit = el('button', 'btn ghost', '编辑');
    bEdit.type = 'button';
    bEdit.addEventListener('click', function () { loadEdit(it.id, kind === 'builtin' ? 'builtin' : it.origin); });
    btns.appendChild(bEdit);
    var bExp = el('button', 'btn ghost', '导出');
    bExp.type = 'button';
    bExp.addEventListener('click', function () { downloadJson(bundle, it.id + '.json'); });
    btns.appendChild(bExp);
    var bCopy = el('button', 'btn ghost', '复制副本');
    bCopy.type = 'button';
    bCopy.addEventListener('click', function () {
      var b = clone(bundle); b.name = (b.name || '主题') + ' · 副本';
      b.id = (b.id || 'theme') + '-copy';
      postJson('/api/theme/library', { action: 'save', bundle: b }).then(function (res) {
        if (res.ok) { loadLibrary(); showWs('已复制为「' + res.d.item.name + '」', true, marketMsg); }
        else showWs((res.d.details || [])[0] || res.d.error || '复制失败', false, marketMsg);
      });
    });
    btns.appendChild(bCopy);
    if (kind === 'item') {
      var bDel = el('button', 'btn ghost', '删除');
      bDel.type = 'button';
      bDel.addEventListener('click', function () {
        if (!window.confirm('确定删除主题「' + it.name + '」？')) return;
        postJson('/api/theme/library', { action: 'delete', id: it.id }).then(function (res) {
          if (res.ok) { loadLibrary(); showWs('已删除', true, marketMsg); }
          else showWs((res.d.details || [])[0] || res.d.error || '删除失败', false, marketMsg);
        });
      });
      btns.appendChild(bDel);
    }
    meta.appendChild(btns);
    card.appendChild(meta);
    return card;
  }

  function renderMarket() {
    marketGrid.textContent = '';
    LIB.builtins.forEach(function (b) {
      marketGrid.appendChild(marketCard({ id: b.id, name: b.name }, 'builtin', b));
    });
    LIB.items.forEach(function (it) {
      marketGrid.appendChild(marketCard(it, 'item', it.bundle));
    });
    document.getElementById('tcMarketCount').textContent =
      '内置 ' + LIB.builtins.length + ' 套 · 主题库 ' + LIB.items.length + '/' +
      (LIB.limits.max_items || 24) + ' 套';
  }

  function loadLibrary() {
    return fetch('/api/theme/library').then(function (r) { return r.json(); }).then(function (d) {
      if (d.error) { showWs(d.error, false, marketMsg); return; }
      LIB = d;
      renderBaseOptions(); renderMarket(); updatePrev();
      if (!EDIT && LIB.builtins.length) loadEdit(LIB.builtins[0].id, 'builtin', true);
    }).catch(function () { showWs('主题库加载失败', false, marketMsg); });
  }

  function saveEdit(apply) {
    if (!EDIT) return;
    var body = { action: 'save', bundle: clone(EDIT) };
    if (EDIT_OVERWRITE) body.overwrite_id = EDIT_OVERWRITE;
    postJson('/api/theme/library', body).then(function (res) {
      if (!res.ok) {
        showWs((res.d.details || [])[0] || res.d.error || '保存失败', false);
        return;
      }
      EDIT = clone(res.d.bundle);
      EDIT_ID = res.d.item.id;
      EDIT_ORIGIN = res.d.item.origin;
      EDIT_OVERWRITE = (EDIT_ORIGIN === 'own') ? EDIT_ID : '';
      currentBaseId = EDIT_ID;
      if (!apply) {
        loadLibrary(); reloadFrame();
        showWs('已保存为「' + EDIT.name + '」（未应用到站点）', true);
      } else {
        applyById('lib:' + EDIT_ID, true);
      }
    }).catch(function () { showWs('保存失败：网络错误', false); });
  }

  function applyById(bid, fromSave) {
    postJson('/api/theme', { bundle_id: bid }).then(function (res) {
      if (!res.ok) { showWs(res.d.error || '应用失败', false); return; }
      reloadFrame(); loadLibrary();
      showWs('已应用并刷新预览' + (fromSave ? '（已自动留快照，可一键回滚）' : ''), true);
    }).catch(function () { showWs('应用失败：网络错误', false); });
  }

  buildForm();
  wsBase.addEventListener('change', function () { loadEdit(wsBase.value, 'auto'); });
  document.getElementById('wsSaveBtn').addEventListener('click', function () { saveEdit(false); });
  document.getElementById('wsApplyBtn').addEventListener('click', function () { saveEdit(true); });
  document.getElementById('wsExportBtn').addEventListener('click', function () {
    if (EDIT) downloadJson(EDIT, (EDIT.id || 'theme') + '.json');
  });
  document.getElementById('wsReloadBtn').addEventListener('click', reloadFrame);
  rollbackBtn.addEventListener('click', function () {
    postJson('/api/theme/library', { action: 'rollback' }).then(function (res) {
      if (res.ok) { reloadFrame(); loadLibrary(); showMsg('已回滚到：' + res.d.label, true); }
      else showMsg(res.d.error || '回滚失败', false);
    }).catch(function () { showMsg('回滚失败：网络错误', false); });
  });
  document.getElementById('tcImportBundleBtn').addEventListener('click', function () {
    var raw = document.getElementById('tcImportBundle').value.trim();
    if (!raw) { showWs('请先粘贴 JSON', false, marketMsg); return; }
    postJson('/api/theme/library', { action: 'import', text: raw }).then(function (res) {
      if (res.ok) {
        document.getElementById('tcImportBundle').value = '';
        loadLibrary();
        showWs('已导入「' + res.d.item.name + '」（第三方 CSS 已禁用，未自动应用）', true, marketMsg);
      } else {
        showWs((res.d.details || [])[0] || res.d.error || '导入失败', false, marketMsg);
      }
    }).catch(function () { showWs('导入失败：网络错误', false, marketMsg); });
  });
  try {
    var saved = localStorage.getItem('tcPreviewUrl');
    if (saved) previewUrl.value = saved;
  } catch (e) {}
  previewUrl.addEventListener('change', function () {
    try { localStorage.setItem('tcPreviewUrl', previewUrl.value.trim()); } catch (e) {}
    reloadFrame();
  });
  loadLibrary().then(function () { reloadFrame(); });

  // 应用预设（点一下立即生效）
  Array.prototype.forEach.call(document.querySelectorAll('.tc-apply'), function (btn) {
    btn.addEventListener('click', function () {
      applyAxios({ pack_id: btn.getAttribute('data-pack') }).then(function (res) {
        if (res.ok) {
          refreshCurrent(res.d, btn.getAttribute('data-name'));
          showMsg('已应用「' + btn.getAttribute('data-name') + '」', true);
          window.setTimeout(function () { window.location.reload(); }, 600);
        } else { showMsg(res.d.error || '应用失败', false); }
      }).catch(function () { showMsg('网络错误', false); });
    });
  });

  // 应用布局主题包：成功后整页刷新，让版式与「当前主题」同步
  Array.prototype.forEach.call(document.querySelectorAll('.tc-apply-bundle'), function (btn) {
    btn.addEventListener('click', function () {
      btn.disabled = true;
      applyAxios({ bundle_id: btn.getAttribute('data-bundle') }).then(function (res) {
        if (res.ok) { window.location.reload(); }
        else { btn.disabled = false; showMsg(res.d.error || '应用失败', false); }
      }).catch(function () { btn.disabled = false; showMsg('网络错误', false); });
    });
  });

  // 读取当前主题到 JSON 框
  document.getElementById('tcExportBtn').addEventListener('click', function () {
    fetch('/api/theme').then(function (r) { return r.json(); }).then(function (d) {
      return fetch('/api/site').then(function (r2) { return r2.json(); }).then(function (s) {
        refreshCurrent({ pack_id: s.theme_pack, light: s.theme_tokens, dark: s.theme_dark_tokens });
        showMsg('已读取当前主题到文本框（在高级设置里）', true);
      });
    }).catch(function () { showMsg('读取失败', false); });
  });

  // 复制
  document.getElementById('tcCopyBtn').addEventListener('click', function () {
    window.__copyText(jsonEl.value).then(function (ok) {
      showMsg(ok ? '已复制到剪贴板' : '已弹窗，请手动复制', ok);
    });
  });

  // 导入并应用
  document.getElementById('tcImportBtn').addEventListener('click', function () {
    var raw = jsonEl.value.trim();
    if (!raw) { showMsg('文本框为空', false); return; }
    var obj;
    try { obj = JSON.parse(raw); } catch (e) { showMsg('JSON 解析失败：' + e.message, false); return; }
    applyAxios({ custom: obj }).then(function (res) {
      if (res.ok) { refreshCurrent(res.d, '自定义配色'); showMsg('已应用自定义主题', true); }
      else { showMsg(res.d.error || '应用失败', false); }
    }).catch(function () { showMsg('网络错误', false); });
  });
})();
