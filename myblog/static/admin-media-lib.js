/* 媒体库：上传/分块/批量选择/移到相册（v7.8.0 从模板内联迁出；参数由 #page-data JSON 块传入） */
(function () {
  var DATA = JSON.parse(document.getElementById('page-data').textContent || '{}');
var CSRF = DATA.csrf || '';
  var SINGLE_MAX = DATA.single_max;
  var status = document.getElementById('upload-status');
  var bar = document.getElementById('upload-bar');
  var detail = document.getElementById('upload-detail');
  var box = document.getElementById('upload-progress');

  function headers(extra) {
    var h = {'X-CSRF-Token': CSRF};
    for (var k in (extra || {})) h[k] = extra[k];
    return h;
  }
  function setProgress(pct, text) {
    box.style.display = 'block';
    bar.style.width = Math.max(0, Math.min(100, pct)) + '%';
    detail.textContent = text || '';
  }
  function finish(msg) {
    status.textContent = msg;
    setProgress(100, msg);
    setTimeout(function () { location.reload(); }, 700);
  }

  function uploadSingle(file) {
    var fd = new FormData();
    fd.append('file', file);
    setProgress(0, '上传中…');
    return fetch(DATA.upload, {
      method: 'POST', body: fd, headers: headers(), credentials: 'same-origin'
    }).then(function (r) { return r.json().then(function (j) { return {ok: r.ok, j: j}; }); })
      .then(function (res) {
        if (!res.ok) throw new Error(res.j.error || '上传失败');
        if (res.j.cloud_error) status.textContent = '云端失败，已存本地：' + res.j.cloud_error;
        finish('上传完成');
      });
  }

  function uploadChunked(file) {
    return fetch(DATA.chunk_init, {
      method: 'POST', credentials: 'same-origin',
      headers: headers({'Content-Type': 'application/json'}),
      body: JSON.stringify({filename: file.name, size: file.size})
    }).then(function (r) { return r.json().then(function (j) { return {ok: r.ok, j: j}; }); })
      .then(function (res) {
        if (!res.ok) throw new Error(res.j.error || '初始化失败');
        var id = res.j.upload_id, size = res.j.chunk_size;
        var total = Math.ceil(file.size / size), i = 0;
        function next() {
          if (i >= total) {
            setProgress(100, '合并中…');
            return fetch(DATA.chunk_done, {
              method: 'POST', credentials: 'same-origin',
              headers: headers({'Content-Type': 'application/json'}),
              body: JSON.stringify({upload_id: id})
            }).then(function (r) { return r.json().then(function (j) { return {ok: r.ok, j: j}; }); })
              .then(function (r2) {
                if (!r2.ok) throw new Error(r2.j.error || '合并失败');
                finish('上传完成（分块 ' + total + ' 块）');
              });
          }
          var blob = file.slice(i * size, Math.min(file.size, (i + 1) * size));
          var fd = new FormData();
          fd.append('upload_id', id);
          fd.append('index', String(i));
          fd.append('chunk', blob, 'part');
          return fetch(DATA.chunk_part, {
            method: 'POST', body: fd, headers: headers(), credentials: 'same-origin'
          }).then(function (r) { return r.json().then(function (j) { return {ok: r.ok, j: j}; }); })
            .then(function (r3) {
              if (!r3.ok) throw new Error(r3.j.error || ('第 ' + (i + 1) + ' 块失败'));
              i += 1;
              setProgress(i / total * 100, '已上传 ' + i + ' / ' + total + ' 块');
              return next();
            });
        }
        return next();
      });
  }

  document.getElementById('media-upload-btn').addEventListener('click', function () {
    document.getElementById('media-file-input').click();
  });
  document.getElementById('media-file-input').addEventListener('change', function (e) {
    var file = e.target.files && e.target.files[0];
    if (!file) return;
    status.textContent = '';
    var p = (file.size > SINGLE_MAX) ? uploadChunked(file) : uploadSingle(file);
    p.catch(function (err) {
      status.textContent = '❌ ' + err.message;
      setProgress(0, '');
    });
    e.target.value = '';
  });

  function copyText(t) {
    if (window.__copyText) return window.__copyText(t);
    return navigator.clipboard.writeText(t).then(function () { return true; });
  }
  Array.prototype.forEach.call(document.querySelectorAll('.copy-url'), function (b) {
    b.addEventListener('click', function () {
      copyText(b.dataset.url).then(function (ok) {
        b.textContent = ok ? '已复制 ✓' : '复制失败';
        setTimeout(function () { b.textContent = '复制 URL'; }, 1600);
      });
    });
  });
  Array.prototype.forEach.call(document.querySelectorAll('.copy-md'), function (b) {
    b.addEventListener('click', function () {
      // 视频也用图片语法：正文渲染时 `_img_to_video()` 会自动转成 <video>
      var text = '![' + (b.dataset.title || '') + '](' + b.dataset.url + ')';
      copyText(text).then(function (ok) {
        b.textContent = ok ? '已复制 ✓' : '复制失败';
        setTimeout(function () { b.textContent = '复制 MD'; }, 1600);
      });
    });
  });

  // ---------------- 加入相册（媒体库侧的横向入口）----------------
  //
  // 只选相册（可选章节），**不填任何字段**。相册标题、日期、图注都在相册侧，
  // 这里只写一条引用。图注留空时前台会自动显示这张图的标题。
  var ALBUM_SECTIONS = DATA.sections || {};
  var EDIT_BASE = DATA.edit_base;
  var TO_ALBUM_URL = DATA.to_album.replace('/0/', '/__ID__/');

  var taMask = document.getElementById('to-album-mask');
  var taSel = document.getElementById('to-album-select');
  var taSec = document.getElementById('to-album-section');
  var taStatus = document.getElementById('to-album-status');
  var taWhich = document.getElementById('to-album-which');
  var taCurId = null;

  // 章节随相册变化。数据在页面加载时一次带过来，选相册不会有等待。
  function fillSections() {
    var list = ALBUM_SECTIONS[taSel.value] || [];
    taSec.innerHTML = '<option value="">未分组</option>';
    list.forEach(function (s) {
      var o = document.createElement('option');
      o.value = String(s.id);
      o.textContent = s.title;
      taSec.appendChild(o);
    });
  }

  // 加入成功后就地补一个标签，不刷新页面 —— 方便连续给多张素材加同一个相册
  function addAlbumTag(mid, albumId, albumTitle) {
    var btn = document.querySelector('.to-album[data-id="' + mid + '"]');
    if (!btn) return;
    var info = btn.closest('.media-card').querySelector('.media-info');
    if (!info) return;
    var wrap = info.querySelector('.media-albums');
    if (!wrap) {
      wrap = document.createElement('div');
      wrap.className = 'media-albums';
      var unused = info.querySelector('.media-unused');
      if (unused) unused.remove();
      info.appendChild(wrap);
    }
    if (wrap.querySelector('[data-album-id="' + albumId + '"]')) return;   // 已在里面
    var a = document.createElement('a');
    a.className = 'media-album-tag';
    a.dataset.albumId = albumId;
    a.href = EDIT_BASE + '/' + albumId + '/edit';
    a.title = '打开这个相册';
    a.textContent = '📚 ' + albumTitle;
    wrap.appendChild(a);
  }

  Array.prototype.forEach.call(document.querySelectorAll('.to-album'), function (b) {
    b.addEventListener('click', function () {
      taCurId = b.dataset.id;
      taWhich.textContent = '素材：' + b.dataset.name;
      taSel.value = '';
      fillSections();
      taStatus.textContent = '';
      taMask.hidden = false;
    });
  });
  document.getElementById('to-album-close').addEventListener('click', function () {
    taMask.hidden = true;
  });
  taMask.addEventListener('click', function (ev) {
    if (ev.target === taMask) taMask.hidden = true;      // 点遮罩关闭
  });
  taSel.addEventListener('change', fillSections);
  document.getElementById('to-album-ok').addEventListener('click', function () {
    if (!taCurId) return;
    if (!taSel.value) { taStatus.textContent = '请先选一个相册'; return; }
    taStatus.textContent = '加入中…';
    fetch(TO_ALBUM_URL.replace('__ID__', taCurId), {
      method: 'POST',
      credentials: 'same-origin',
      headers: headers({ 'Content-Type': 'application/json' }),
      body: JSON.stringify({ album_id: taSel.value, section_id: taSec.value })
    }).then(function (r) { return r.json(); }).then(function (d) {
      if (!d.ok) { taStatus.textContent = '❌ ' + (d.msg || '加入失败'); return; }
      addAlbumTag(taCurId, d.album_id, d.album_title);
      taMask.hidden = true;
    }).catch(function (e) {
      taStatus.textContent = '❌ ' + e.message;
    });
  });

  var metaPanel = document.getElementById('meta-panel');
  Array.prototype.forEach.call(document.querySelectorAll('.edit-meta'), function (b) {
    b.addEventListener('click', function () {
      document.getElementById('meta-id').value = b.dataset.id;
      document.getElementById('meta-title').value = b.dataset.title;
      document.getElementById('meta-folder').value = b.dataset.folder;
      document.getElementById('meta-poster').value = b.dataset.poster;
      document.getElementById('meta-public').checked = b.dataset.public === '1';
      metaPanel.style.display = 'block';
      metaPanel.scrollIntoView({behavior: 'smooth', block: 'center'});
    });
  });
  document.getElementById('meta-cancel').addEventListener('click', function () {
    metaPanel.style.display = 'none';
  });

  Array.prototype.forEach.call(document.querySelectorAll('.del-media'), function (f) {
    f.addEventListener('submit', function (e) {
      var name = f.querySelector('input[name="name"]').value;
      if (!confirm('确定删除 ' + name + ' ？引用它的文章会裂图/失去视频。')) e.preventDefault();
    });
  });

  // v4.7.4：把媒体库里的图直接设为首屏亮色壁纸（超管专属按钮）
  Array.prototype.forEach.call(document.querySelectorAll('.set-wallpaper'), function (b) {
    b.addEventListener('click', function () {
      var url = b.dataset.url, name = b.dataset.name;
      if (!confirm('把「' + name + '」设为亮色模式壁纸？\n会同时启用壁纸；暗色壁纸保持不变。')) return;
      fetch('/api/theme').then(function (r) { return r.json(); }).then(function (d) {
        var wp = (d && d.wallpaper) || {};
        return fetch('/api/theme', {
          method: 'POST',
          headers: {'Content-Type': 'application/json', 'X-CSRF-Token': CSRF},
          body: JSON.stringify({wallpaper: {
            enabled: true, light: url, dark: wp.dark || '',
            overlay: (typeof wp.overlay === 'number') ? wp.overlay : 0.35
          }})
        });
      }).then(function (r) {
        return r.json().then(function (d) { return {ok: r.ok, d: d}; });
      }).then(function (res) {
        status.textContent = res.ok ? ('已设为亮色壁纸：' + name)
                                    : ('设置失败：' + ((res.d && res.d.error) || '未知错误'));
      }).catch(function () { status.textContent = '设置失败：网络错误'; });
    });
  });
})();
