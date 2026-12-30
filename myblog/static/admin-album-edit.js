/* 相册编辑：分区/条目编排、拖拽排序、上传与媒体选择（v7.8.0 从模板内联迁出；参数由 #page-data JSON 块传入） */
var DATA = JSON.parse(document.getElementById('page-data').textContent || '{}');
var CSRF = DATA.csrf || '';
var AID = DATA.aid;
var BASE = DATA.base;

// 后端在框架层出错时（500 / 413 / 会话过期跳登录页）返回的是 **HTML**，
// 直接 `r.json()` 会抛 `Unexpected token '<', "<!DOCTYPE "... is not valid JSON`
// —— 用户完全看不懂，也不知道该找谁（v5.2.1 线上实测：分块上传 500 就是这样）。
// 统一在这里翻成人话，并带上状态码，至少能对症。
async function readJson(r) {
  var text = await r.text();
  try {
    return JSON.parse(text);
  } catch (e) {
    if (r.status === 413) throw new Error('文件太大，被服务器拒绝（413）');
    if (r.status === 401 || r.status === 403) throw new Error('登录状态可能已失效，刷新页面重新登录后再试');
    if (r.status === 502 || r.status === 504) throw new Error('服务器处理超时（' + r.status + '），请稍后重试');
    var tip = text.replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ').trim().slice(0, 90);
    throw new Error('服务器返回了非预期内容（HTTP ' + r.status + '）' + (tip ? '：' + tip : ''));
  }
}

function post(url, data) {
  return fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': CSRF },
    body: JSON.stringify(data || {})
  }).then(readJson);
}

function api(url) {
  return fetch(url, { headers: { 'Accept': 'application/json' } }).then(readJson);
}

function fail(res) {
  alert((res && res.msg) || '操作失败');
}

// ---------------------------------------------------------------- 上传并加入
//
// 为什么放在这里：原先「上传」只存在于媒体库页，加照片的路径是
//   相册页 → 媒体库 → 上传 → 回相册页 → 打开选择器 → 找到刚传的 → 勾选 → 加入
// 上传完直接落到「加入章节」下拉选中的位置，这个来回就没了。
//
// 沿用媒体库同一套接口（单请求 + 分块三件套），阈值也取同一个配置项，
// 避免两处各写一套逻辑、日后一边改了另一边忘。

var SINGLE_MAX = DATA.single_max;
var URL_UPLOAD = DATA.upload;
var URL_CHUNK_INIT = DATA.chunk_init;
var URL_CHUNK_PART = DATA.chunk_part;
var URL_CHUNK_DONE = DATA.chunk_done;

function jsonHeaders() {
  return { 'Content-Type': 'application/json', 'X-CSRF-Token': CSRF };
}

// 传一个文件，返回它的 media id（后续用它加入相册）
async function uploadOne(file) {
  if (file.size <= SINGLE_MAX) {
    var fd = new FormData();
    fd.append('file', file);
    var r = await fetch(URL_UPLOAD, {
      method: 'POST', body: fd, credentials: 'same-origin',
      headers: { 'X-CSRF-Token': CSRF }
    });
    var j = await readJson(r);
    if (!r.ok) throw new Error(j.error || (file.name + ' 上传失败'));
    return j.id;
  }

  // 大文件分块：绕开 gunicorn 的请求超时
  var ir = await fetch(URL_CHUNK_INIT, {
    method: 'POST', credentials: 'same-origin', headers: jsonHeaders(),
    body: JSON.stringify({ filename: file.name, size: file.size })
  });
  var ij = await readJson(ir);
  if (!ir.ok) throw new Error(ij.error || '分块初始化失败');
  var uid = ij.upload_id, size = ij.chunk_size;
  var total = Math.ceil(file.size / size);

  for (var i = 0; i < total; i++) {
    var blob = file.slice(i * size, Math.min(file.size, (i + 1) * size));
    var pfd = new FormData();
    pfd.append('upload_id', uid);
    pfd.append('index', String(i));
    pfd.append('chunk', blob, 'part');
    var pr = await fetch(URL_CHUNK_PART, {
      method: 'POST', body: pfd, credentials: 'same-origin',
      headers: { 'X-CSRF-Token': CSRF }
    });
    var pj = await readJson(pr);
    if (!pr.ok) throw new Error(pj.error || ('第 ' + (i + 1) + ' 块失败'));
    setUploadStatus(file.name + '：' + (i + 1) + ' / ' + total + ' 块');
  }

  var cr = await fetch(URL_CHUNK_DONE, {
    method: 'POST', credentials: 'same-origin', headers: jsonHeaders(),
    body: JSON.stringify({ upload_id: uid })
  });
  var cj = await readJson(cr);
  if (!cr.ok) throw new Error(cj.error || '合并失败');
  return cj.id;
}

function setUploadStatus(text) {
  var el = document.getElementById('picker-upload-status');
  if (el) el.textContent = text || '';
}

document.getElementById('picker-upload').addEventListener('click', function () {
  document.getElementById('picker-file').click();
});

document.getElementById('picker-file').addEventListener('change', async function (ev) {
  var files = Array.prototype.slice.call(ev.target.files || []);
  if (!files.length) return;
  var secSel = document.getElementById('picker-section');
  var sectionId = secSel ? secSel.value : '';
  var ids = [];
  try {
    for (var i = 0; i < files.length; i++) {
      setUploadStatus('上传 ' + (i + 1) + ' / ' + files.length + '：' + files[i].name);
      ids.push(await uploadOne(files[i]));
    }
    setUploadStatus('加入相册…');
    var res = await post(BASE + '/' + AID + '/items',
                         { media_ids: ids.join(','), section_id: sectionId });
    if (!res.ok) throw new Error(res.msg || '加入相册失败');
    setUploadStatus('已加入 ' + ids.length + ' 项，正在刷新…');
    location.reload();
  } catch (err) {
    setUploadStatus('❌ ' + err.message);
  } finally {
    ev.target.value = '';        // 允许再次选择同一个文件
  }
});

document.addEventListener('click', function (ev) {
  var btn = ev.target.closest('button[data-role]');
  if (!btn) return;
  var role = btn.dataset.role;
  var card = btn.closest('.album-item');
  var sec = btn.closest('.album-section');
  var itemId = card && card.dataset.itemId;

  if (role === 'del' && itemId) {
    if (!confirm('从相册移除这一项？（媒体文件仍保留在媒体库）')) return;
    post(BASE + '/' + AID + '/items/' + itemId + '/delete').then(function (r) {
      if (r.ok) card.remove(); else fail(r);
    });
    return;
  }
  if ((role === 'up' || role === 'down') && itemId) {
    var wrap = card.parentNode;
    if (role === 'up' && card.previousElementSibling) {
      wrap.insertBefore(card, card.previousElementSibling);
    } else if (role === 'down' && card.nextElementSibling) {
      wrap.insertBefore(card.nextElementSibling, card);
    } else { return; }
    var ids = [].map.call(wrap.querySelectorAll('[data-item-id]'), function (el) { return el.dataset.itemId; });
    post(BASE + '/' + AID + '/items/sort', { ids: ids.join(',') });
    return;
  }
  if (role === 'cover' && itemId) {
    if (!card.querySelector('img')) { alert('视频请先设置封面图，再作为相册封面'); return; }
    document.getElementById('f-cover').value = card.dataset.mediaId || '';
    alert('已填入封面媒体 ID，记得点「保存相册信息」');
    return;
  }
  if (role === 's-del' && sec) {
    var sid = sec.dataset.sectionId;
    if (!sid) return;
    if (!confirm('删除这个章节？其下照片会回到「未分组」，不会被删除。')) return;
    post(BASE + '/' + AID + '/sections/' + sid + '/delete').then(function (r) {
      if (r.ok) location.reload(); else fail(r);
    });
    return;
  }
  if (role === 's-save' && sec) {
    var sid2 = sec.dataset.sectionId;
    if (!sid2) return;
    post(BASE + '/' + AID + '/sections/' + sid2, {
      title: sec.querySelector('[data-role="s-title"]').value,
      summary: sec.querySelector('[data-role="s-summary"]').value
    }).then(function (r) {
      if (r.ok) { btn.textContent = '已保存'; setTimeout(function () { btn.textContent = '保存章节'; }, 1200); }
      else fail(r);
    });
    return;
  }
  if (role === 'pick') {
    openPicker(btn.dataset.section || '');
    return;
  }
});

// 名字只有一份：这里发的是 media_title，后端写 media_asset.title。
// 成功给一下「已同步」的视觉反馈 —— 没有反馈时用户不知道这个名字
// 到底是只改了相册、还是真的进了媒体库（v5.2.0 就栽在「以为是两份」上）。
document.addEventListener('change', function (ev) {
  var input = ev.target.closest('input[data-role="title"]');
  if (!input) return;
  var card = input.closest('.album-item');
  post(BASE + '/' + AID + '/items/' + card.dataset.itemId, { media_title: input.value })
    .then(function (r) {
      if (!r.ok) { fail(r); return; }
      input.classList.add('is-synced');
      setTimeout(function () { input.classList.remove('is-synced'); }, 1200);
    });
});

document.getElementById('btn-add-section').addEventListener('click', function () {
  var title = prompt('章节名，如「D1 畲乡之窗」');
  if (title === null) return;
  post(BASE + '/' + AID + '/sections', { title: title }).then(function (r) {
    if (r.ok) location.reload(); else fail(r);
  });
});

var pickerSel = {};
function openPicker(sectionId) {
  document.getElementById('picker-section').value = sectionId || '';
  document.getElementById('picker-mask').hidden = false;
  pickerSel = {};
  loadPicker(1);
}
function loadPicker(page) {
  var q = document.getElementById('picker-q').value.trim();
  var kind = document.getElementById('picker-kind').value;
  var url = DATA.picker + "?page=" + page +
            "&q=" + encodeURIComponent(q) + "&kind=" + encodeURIComponent(kind);
  api(url).then(function (res) {
    var grid = document.getElementById('picker-grid');
    grid.innerHTML = '';
    (res.items || []).forEach(function (m) {
      // 用 div + role=button，不用 <button>。
      //
      // 🔴 <button> 内部有一个匿名的内容盒，子元素的高度**不会**撑开按钮本身：
      //    实测缩略图 span 是 147×147，外层 button 却只有 86 高，
      //    于是每格只露出图片上半截、下半截被 overflow:hidden 裁掉 ——
      //    手机上看起来就是「一张张图叠在一起，很容易选错」。
      //    换成普通块级元素后，高度正常由内容决定。
      var cell = document.createElement('div');
      cell.className = 'album-picker-cell';
      cell.setAttribute('role', 'button');
      cell.tabIndex = 0;
      cell.dataset.mid = m.id;
      // 缩略图包一层 .album-picker-thumb：1:1 由这个块级 span 撑。
      cell.innerHTML = '<span class="album-picker-thumb">' + (m.thumb
        ? '<img src="' + m.thumb + '" alt="" loading="lazy">'
        : '<span class="album-picker-nothumb">' + (m.kind === 'video' ? '视频' : '无预览') + '</span>')
        + '</span>';
      // 名字压在缩略图底部：手机上一屏七八张，只靠画面分不清哪张是哪张。
      // 用 textContent 赋值（不拼 HTML 字符串），标题里的尖括号不会被当成标签。
      if (m.title) {
        var nm = document.createElement('span');
        nm.className = 'album-picker-name';
        nm.textContent = m.title;
        cell.appendChild(nm);
      }
      function toggle() {
        if (pickerSel[m.id]) { delete pickerSel[m.id]; cell.classList.remove('on'); }
        else { pickerSel[m.id] = 1; cell.classList.add('on'); }
        document.getElementById('picker-status').textContent = '已选 ' + Object.keys(pickerSel).length + ' 项';
      }
      cell.addEventListener('click', toggle);
      cell.addEventListener('keydown', function (ev) {
        if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); toggle(); }
      });
      grid.appendChild(cell);
    });
  });
}
document.getElementById('picker-close').addEventListener('click', function () {
  document.getElementById('picker-mask').hidden = true;
});
document.getElementById('picker-q').addEventListener('change', function () { loadPicker(1); });
document.getElementById('picker-kind').addEventListener('change', function () { loadPicker(1); });
document.getElementById('picker-add').addEventListener('click', function () {
  var ids = Object.keys(pickerSel);
  if (!ids.length) { alert('先点选要加入的素材'); return; }
  post(BASE + '/' + AID + '/items', {
    media_ids: ids.join(','),
    section_id: document.getElementById('picker-section').value || ''
  }).then(function (r) {
    if (r.ok) location.reload(); else fail(r);
  });
});
