/* 文章编辑页：Markdown 预览 / 自动保存 / 上传 / 相册选图 / AI 摘要（v7.8.0 从模板内联迁出；参数由 #page-data JSON 块传入） */
(function () {
  "use strict";
  var form = document.getElementById("post-form");
  var ta = document.getElementById("content");
  var DATA = JSON.parse(document.getElementById('page-data').textContent || '{}');
var postId = DATA.post_id;
  var csrf = (function () {
    var el = form.querySelector('input[name="csrf_token"]');
    return el ? el.value : "";
  })();
  var AUTO_URL = DATA.auto_url || "";

  /* ---------- 字数统计（复用后端口径：中文字 + 英文词，300 字/分） ---------- */
  var wcEl = document.getElementById("word-count");
  var rmEl = document.getElementById("reading-min");
  function count() {
    var t = ta.value || "";
    var cjk = (t.match(/[\u4e00-\u9fff]/g) || []).length;
    var words = (t.match(/[A-Za-z0-9]+/g) || []).length;
    var total = cjk + words;
    if (wcEl) wcEl.textContent = total;
    if (rmEl) rmEl.textContent = Math.max(1, Math.round(total / 300));
  }

  /* ---------- 实时预览（防抖 400ms，走后端同一渲染管线） ---------- */
  var previewPane = document.getElementById("md-preview");
  var pvTimer = null;
  function doPreview() {
    if (previewPane.getAttribute("data-state") === "busy") { schedulePreview(); return; }
    previewPane.setAttribute("data-state", "busy");
    var body = new URLSearchParams();
    body.append("content", ta.value || "");
    fetch(DATA.md_preview, {
      method: "POST",
      headers: { "X-CSRF-Token": csrf, "Content-Type": "application/x-www-form-urlencoded" },
      body: body.toString()
    }).then(function (r) { return r.text(); }).then(function (html) {
      previewPane.innerHTML = html;
      previewPane.setAttribute("data-state", "done");
      if (window.applyHighlightTheme) window.applyHighlightTheme();
    }).catch(function () {
      previewPane.setAttribute("data-state", "done");
    });
  }
  function schedulePreview() {
    if (pvTimer) clearTimeout(pvTimer);
    pvTimer = setTimeout(doPreview, 400);
  }

  /* ---------- 云端自动保存（仅已保存过的文章；新建文章首次点「保存」后生效） ---------- */
  var autoState = document.getElementById("autosave-state");
  var autoTimer = null;
  var pendingAuto = false;
  function formObj() {
    var o = {};
    new FormData(form).forEach(function (v, k) { o[k] = v; });
    var cat = document.getElementById("sel-category");
    var ser = document.getElementById("sel-series");
    if (cat && cat.value === "__new__") {
      o.category_id = "";
      o.new_category_name = (document.getElementById("new-category-name").value || "").trim();
    }
    if (ser && ser.value === "__new__") {
      o.series_id = "";
      o.new_series_name = (document.getElementById("new-series-name").value || "").trim();
    }
    return o;
  }
  function setAuto(msg) {
    if (autoState) autoState.textContent = msg || "";
  }
  function doAuto() {
    if (postId <= 0 || !AUTO_URL) { pendingAuto = false; return; }
    pendingAuto = false;
    fetch(AUTO_URL, {
      method: "POST",
      headers: { "X-CSRF-Token": csrf, "Content-Type": "application/json" },
      body: JSON.stringify(formObj())
    }).then(function (r) { return r.json(); }).then(function (d) {
      setAuto(d.ok ? ("☁️ 已自动保存 " + (d.saved_at || "")) : ("⚠️ " + (d.error || "保存失败")));
      if (!d.ok) pendingAuto = true;
    }).catch(function () { setAuto("⚠️ 自动保存失败，恢复输入后将重试"); pendingAuto = true; });
  }
  function scheduleAuto() {
    if (autoTimer) clearTimeout(autoTimer);
    autoTimer = setTimeout(function () {
      if (pendingAuto) return;
      setAuto("⏳ 正在自动保存…");
      doAuto();
    }, 4000);
  }
  function onContentChange() {
    count();
    schedulePreview();
    scheduleAuto();
  }
  ta.addEventListener("input", onContentChange);
  form.addEventListener("change", function () { scheduleAuto(); });

  /* ---------- 工具栏 ---------- */
  function mdWrap(before, after, ph) {
    var s = ta.selectionStart, e = ta.selectionEnd, v = ta.value;
    var sel = v.slice(s, e) || ph || "";
    ta.value = v.slice(0, s) + before + sel + after + v.slice(e);
    ta.focus();
    var ns = s + before.length;
    ta.setSelectionRange(ns, ns + sel.length);
    ta.dispatchEvent(new Event("input", { bubbles: true }));
  }
  function mdLine(prefix) {
    var s = ta.selectionStart;
    var v = ta.value;
    var lineStart = v.lastIndexOf("\n", s - 1) + 1;
    var lineEnd = v.indexOf("\n", s);
    if (lineEnd < 0) lineEnd = v.length;
    var line = v.slice(lineStart, lineEnd);
    var nl = prefix + line.replace(/^(#{1,6}\s|\*\s|\d+\.\s|>\s)+/, "");
    ta.value = v.slice(0, lineStart) + nl + v.slice(lineEnd);
    ta.focus();
    ta.setSelectionRange(lineStart + nl.length, lineStart + nl.length);
    ta.dispatchEvent(new Event("input", { bubbles: true }));
  }
  var CMD = {
    bold: function () { mdWrap("**", "**", "加粗文字"); },
    italic: function () { mdWrap("*", "*", "斜体文字"); },
    h2: function () { mdLine("## "); },
    h3: function () { mdLine("### "); },
    quote: function () { mdLine("> "); },
    ul: function () { mdLine("- "); },
    ol: function () { mdLine("1. "); },
    code: function () { mdWrap("```\n", "\n```", "代码"); },
    link: function () { mdWrap("[", "](https://)", "链接文字"); },
    table: function () {
      mdWrap("\n| 列1 | 列2 |\n| --- | --- |\n| 内容 | 内容 |\n", "", "表格");
    },
    img: function () { var b = document.getElementById("upload-btn"); if (b) b.click(); }
  };
  form.querySelectorAll("[data-cmd]").forEach(function (b) {
    b.addEventListener("click", function () { var f = CMD[b.getAttribute("data-cmd")]; if (f) f(); });
  });

  /* ---------- 分栏 / 仅编辑 / 仅预览 ---------- */
  var stage = document.getElementById("md-stage");
  document.getElementById("md-view-switch").querySelectorAll("button").forEach(function (b) {
    b.addEventListener("click", function () {
      var v = b.getAttribute("data-view");
      stage.className = "md-stage view-" + v;
      document.querySelectorAll("#md-view-switch button").forEach(function (x) {
        x.classList.toggle("active", x === b);
      });
      if (v !== "edit" && previewPane && previewPane.getAttribute("data-state") !== "done" && !ta.value) { }
      if (v !== "edit") doPreview();
    });
  });

  /* ---------- 快捷键：Ctrl+S 保存 / Ctrl+B 粗体 / Ctrl+K 链接 ---------- */
  document.addEventListener("keydown", function (e) {
    if (!(e.ctrlKey || e.metaKey)) return;
    var k = e.key.toLowerCase();
    if (k === "s") {
      e.preventDefault();
      if (ta.value.trim() && !(document.getElementById("f-title").value || "").trim()) {
        alert("请先填写标题");
        document.getElementById("f-title").focus();
        return;
      }
      clearAutoTimers();
      form.submit();
    } else if (k === "b") {
      e.preventDefault(); CMD.bold();
    } else if (k === "k") {
      e.preventDefault(); CMD.link();
    }
  });

  /* ---------- 就地新建展开/收起 ---------- */
  var catSel = document.getElementById("sel-category");
  var serSel = document.getElementById("sel-series");
  function clearNewFields() {
    // 未处于「新建」态时，清空就地新建输入框，避免残留值被后端误建分类
    var c = document.getElementById("new-category-name");
    var s = document.getElementById("new-series-name");
    if (catSel && catSel.value !== "__new__" && c) c.value = "";
    if (serSel && serSel.value !== "__new__" && s) s.value = "";
  }
  function qcToggle(selId, qcId, inputId) {
    var sel = document.getElementById(selId);
    var qc = document.getElementById(qcId);
    var inp = document.getElementById(inputId);
    if (!sel || !qc || !inp) return;
    sel.addEventListener("change", function () {
      qc.style.display = sel.value === "__new__" ? "" : "none";
      if (sel.value === "__new__") inp.focus();
    });
    document.querySelectorAll('[data-cancel="' + qcId + '"]').forEach(function (b) {
      b.addEventListener("click", function () {
        qc.style.display = "none";
        sel.value = "";
        inp.value = "";
        sel.dispatchEvent(new Event("change", { bubbles: true }));
      });
    });
  }
  qcToggle("sel-category", "qc-category", "new-category-name");
  qcToggle("sel-series", "qc-series", "new-series-name");

  /* ---------- 立即发布 / 定时互斥 ---------- */
  var chkP = document.getElementById("published-chk");
  var dtS = document.getElementById("scheduled-at");
  if (chkP && dtS) {
    chkP.addEventListener("change", function () { if (chkP.checked) dtS.value = ""; });
    dtS.addEventListener("change", function () { if (dtS.value) chkP.checked = false; });
  }

  /* ---------- 新建文章：localStorage 本地草稿兜底（云端自动保存仅对已有文章） ---------- */
  var locKey = "draft:llhhy:" + (postId || "new");
  var savedLocally = false;
  function snapLocal() {
    if (postId > 0) return;      // 已有文章走云端，不再写本地
    var t = (document.getElementById("f-title").value || "").trim();
    if (!t) return;
    var d = {
      title: document.getElementById("f-title").value,
      summary: document.getElementById("f-summary").value,
      content: ta.value,
      tags: document.getElementById("f-tags").value,
      cover: document.getElementById("cover").value
    };
    try { localStorage.setItem(locKey, JSON.stringify(d)); savedLocally = true; } catch (e) {}
  }
  function restoreLocal() {
    if (postId > 0) return;
    var raw = null;
    try { raw = localStorage.getItem(locKey); } catch (e) {}
    if (!raw) return;
    var d = JSON.parse(raw);
    if (!d || !d.title) return;
    document.getElementById("f-title").value = d.title || "";
    document.getElementById("f-summary").value = d.summary || "";
    ta.value = d.content || "";
    document.getElementById("f-tags").value = d.tags || "";
    document.getElementById("cover").value = d.cover || "";
    var bar = document.createElement("div");
    bar.className = "draft-tip";
    bar.style.cssText = "background:#fff8e6;color:#8a6d1a;border:1px solid #f3e2b8;padding:8px 12px;border-radius:8px;margin-bottom:14px;font-size:var(--type-sm, 13px);";
    bar.textContent = "📝 已恢复上次未保存的新稿（本地草稿），可继续编辑或直接保存。";
    form.insertBefore(bar, form.firstChild);
    count(); doPreview();
  }
  function clearLocal() { try { localStorage.removeItem(locKey); } catch (e) {} }
  var locTimer = null;
  function scheduleLocal() {
    if (postId > 0) return;
    if (locTimer) clearTimeout(locTimer);
    locTimer = setTimeout(snapLocal, 2500);
  }
  ta.addEventListener("input", scheduleLocal);
  document.getElementById("f-title").addEventListener("input", scheduleLocal);

  function clearAutoTimers() {
    if (pvTimer) clearTimeout(pvTimer);
    if (autoTimer) clearTimeout(autoTimer);
    if (locTimer) clearTimeout(locTimer);
    clearLocal();
  }
  window.addEventListener("beforeunload", function () { if (postId > 0) doAuto(); else snapLocal(); });

  /* ---------- 预览链接复制 ---------- */
  var pvBtn = document.getElementById("preview-link-btn");
  if (pvBtn) {
    var pvUrl = location.origin + (DATA.preview_url || "");
    pvBtn.addEventListener("click", function () {
      var done = function () { pvBtn.textContent = "✅ 已复制，24 小时内可分享"; setTimeout(function () { pvBtn.textContent = "🔗 复制未发布预览链接"; }, 2500); };
      window.__copyText(pvUrl).then(function (ok) { if (ok) done(); });
    });
  }

  /* ---------- 提交：清空本地草稿与挂起计时器 ---------- */
  // v3.17.0：A 内容 AI —— 一键生成文章摘要 + 标签建议（存 Setting，零表结构变更）
  (function () {
    var aiBtn = document.getElementById("ai-summary-btn");
    var aiBox = document.getElementById("ai-summary-box");
    if (!aiBtn || !aiBox) return;
    aiBtn.addEventListener("click", function () {
      var old = aiBtn.textContent;
      aiBtn.disabled = true;
      aiBtn.textContent = "⏳ 生成中…";
      aiBox.style.display = "block";
      aiBox.textContent = "正在调用模型，请稍候…";
      fetch("/api/ai/summary/" + (DATA.ai_slug || ""), {
        method: "POST",
        headers: { "X-CSRF-Token": csrf, "Content-Type": "application/json" },
        body: "{}"
      }).then(function (r) {
        return r.json().then(function (d) { return { ok: r.ok, d: d }; });
      }).then(function (res) {
        if (res.ok && res.d && res.d.ok) {
          aiBox.textContent = "🤖 AI 摘要：" + res.d.summary +
            (res.d.tags ? "　｜　标签建议：" + res.d.tags : "");
        } else {
          aiBox.textContent = "⚠️ " + ((res.d && res.d.error) || "生成失败");
        }
      }).catch(function () {
        aiBox.textContent = "⚠️ 网络错误，请稍后重试";
      }).then(function () {
        aiBtn.disabled = false;
        aiBtn.textContent = old;
      });
    });
  })();

  form.addEventListener("submit", function () {
    clearNewFields();
    clearAutoTimers();
  });

  restoreLocal();
  count();
  if (previewPane && ta.value.trim()) schedulePreview();
  if (postId <= 0 && savedLocally === false) setAuto("新建文章：点「保存」一次后开启云端自动保存");
})();

/* ---------- v5.3.0 写文章页：从相册拉素材 / 插入相册卡片 ----------
 * 两个弹层都是**只读选取**，不改任何数据 —— 与相册编排页共用
 * `/admin/albums/media-picker`（挑素材）与 `/admin/albums/picker-list`（挑相册），
 * 不新增写入接口，也就不存在「写文章把相册改坏」的可能。
 */
(function () {
  "use strict";
  var DATA = JSON.parse(document.getElementById('page-data').textContent || '{}');
  var ta = document.getElementById("content");
  var PICK_URL = DATA.pick_url;
  var LIST_URL = DATA.list_url;
  var albumCache = null;

  function esc(s) {
    return String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;")
      .replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  }
  // Markdown 的 alt 里出现 ] 会把语法截断 —— 去掉方括号而不是转义（转义后仍会露出反斜杠）
  function altText(s) { return String(s || "").replace(/[\[\]]/g, "").trim(); }
  function flash(msg) {
    var st = document.getElementById("upload-status");
    if (st) st.textContent = msg;
  }

  /* 图片/视频：插在光标处，**连续点就顺着往下排**（游记是按顺序挑图的） */
  function insertAtCursor(tag) {
    var s = ta.selectionStart, e = ta.selectionEnd, v = ta.value;
    ta.value = v.slice(0, s) + tag + v.slice(e);
    var pos = s + tag.length;
    ta.focus();
    ta.setSelectionRange(pos, pos);
    ta.dispatchEvent(new Event("input", { bubbles: true }));
  }
  /* 块级语法（@album[slug]）必须**独占一段**：渲染侧只认被 Markdown 包成
   * <p>@album[slug]</p> 的形态，写在一行文字中间不会变成卡片。 */
  function insertBlock(tag) {
    var s = ta.selectionStart, e = ta.selectionEnd, v = ta.value;
    var head = v.slice(0, s), tail = v.slice(e);
    if (head && !/\n\s*$/.test(head)) { head += "\n\n"; }
    else if (head && !/\n\n$/.test(head)) { head += "\n"; }
    if (tail && !/^\n/.test(tail)) { tail = "\n\n" + tail; }
    ta.value = head + tag + tail;
    var pos = head.length + tag.length;
    ta.focus();
    ta.setSelectionRange(pos, pos);
    ta.dispatchEvent(new Event("input", { bubbles: true }));
  }

  /* ---------------- 弹层一：从相册选图 ---------------- */
  var ampMask = document.getElementById("amp-mask");
  var ampAlbum = document.getElementById("amp-album");
  var ampQ = document.getElementById("amp-q");
  var ampKind = document.getElementById("amp-kind");
  var ampGrid = document.getElementById("amp-grid");
  var ampStatus = document.getElementById("amp-status");
  var ampLoaded = false, ampInserted = 0, ampTimer = null;

  function ampLoad() {
    if (!ampGrid) return;
    ampGrid.innerHTML = '<p class="muted" style="padding:10px;">加载中…</p>';
    var qs = "size=48&album_id=" + encodeURIComponent(ampAlbum ? ampAlbum.value : "") +
             "&q=" + encodeURIComponent((ampQ && ampQ.value || "").trim()) +
             "&kind=" + encodeURIComponent(ampKind ? ampKind.value : "");
    fetch(PICK_URL + "?" + qs, { credentials: "same-origin" })
      .then(function (r) { return r.json(); })
      .then(function (d) {
        var items = (d && d.items) || [];
        ampGrid.innerHTML = "";
        if (!items.length) {
          ampGrid.innerHTML = '<p class="muted" style="padding:10px;">没有匹配的素材（换个相册或清掉搜索词试试）</p>';
          return;
        }
        items.forEach(function (m) {
          var cell = document.createElement("button");
          cell.type = "button";
          cell.className = "album-picker-cell";
          var name = m.title || ("素材 #" + m.id);
          cell.title = name + (m.kind === "video" ? "（视频）" : "");
          var thumb = m.thumb || m.url || "";
          cell.innerHTML =
            '<span class="album-picker-thumb">' +
            (thumb ? '<img src="' + esc(thumb) + '" alt="">'
                   : '<span class="album-picker-nothumb">无预览</span>') +
            '</span><span class="album-picker-name">' + esc(name) + '</span>';
          cell.addEventListener("click", function () {
            // 视频也写成图片语法：渲染管线会把 src 指向 .mp4 的 <img> 换成 <video>
            insertAtCursor("\n![" + altText(name) + "](" + m.url + ")\n");
            ampInserted += 1;
            if (ampStatus) ampStatus.textContent = "已插入 " + ampInserted + " 项（继续点可接着插）";
            flash("已从相册插入 ✓");
          });
          ampGrid.appendChild(cell);
        });
      })
      .catch(function () {
        ampGrid.innerHTML = '<p class="muted" style="padding:10px;">加载失败，请重试</p>';
      });
  }

  function ampFillAlbums(items) {
    if (!ampAlbum) return;
    var opts = '<option value="">— 全部素材 —</option>';
    items.forEach(function (a) {
      opts += '<option value="' + a.id + '">' + esc(a.title) + '（' + a.count + '）</option>';
    });
    ampAlbum.innerHTML = opts;
  }

  function ampOpen() {
    if (!ampMask) return;
    ampMask.hidden = false;
    ampInserted = 0;
    if (ampStatus) ampStatus.textContent = "点一张即插到正文光标处，可连着点（按相册里的顺序往下排）";
    if (!ampLoaded) {
      ampLoaded = true;
      fetch(LIST_URL, { credentials: "same-origin" })
        .then(function (r) { return r.json(); })
        .then(function (d) {
          albumCache = (d && d.items) || [];
          ampFillAlbums(albumCache);
          ampLoad();
        })
        .catch(function () { ampLoad(); });
    } else {
      ampLoad();
    }
  }

  var ampBtn = document.getElementById("album-pick-btn");
  if (ampBtn) ampBtn.addEventListener("click", ampOpen);
  if (ampAlbum) ampAlbum.addEventListener("change", ampLoad);
  if (ampKind) ampKind.addEventListener("change", ampLoad);
  if (ampQ) ampQ.addEventListener("input", function () {
    if (ampTimer) clearTimeout(ampTimer);
    ampTimer = setTimeout(ampLoad, 300);
  });
  var ampClose = document.getElementById("amp-close");
  if (ampClose) ampClose.addEventListener("click", function () { ampMask.hidden = true; });
  if (ampMask) ampMask.addEventListener("click", function (e) {
    if (e.target === ampMask) ampMask.hidden = true;
  });

  /* ---------------- 弹层二：插入相册卡片 ---------------- */
  var acpMask = document.getElementById("acp-mask");
  var acpGrid = document.getElementById("acp-grid");

  function acpRender(items) {
    if (!acpGrid) return;
    acpGrid.innerHTML = "";
    if (!items.length) {
      acpGrid.innerHTML = '<p class="muted" style="padding:10px;">还没有相册 —— 先去「📚 相册」建一个再来</p>';
      return;
    }
    items.forEach(function (a) {
      var row = document.createElement("button");
      row.type = "button";
      row.className = "acp-row";
      var sub = [a.event_date, a.location].filter(function (x) { return !!x; }).map(esc).join(" · ");
      row.innerHTML =
        '<span class="acp-cover">' + (a.cover ? '<img src="' + esc(a.cover) + '" alt="">' : '') + '</span>' +
        '<span class="acp-body">' +
          '<span class="acp-title">' + esc(a.title) +
            (a.is_public ? '' : ' <b class="acp-lock">🔒 私密</b>') + '</span>' +
          (a.summary ? '<span class="acp-sub">' + esc(a.summary) + '</span>' : '') +
          '<span class="acp-meta">' + (sub ? esc(sub) + "　" : "") + "共 " + a.count +
            " 项　<code>@album[" + esc(a.slug) + "]</code></span>" +
        '</span>';
      row.addEventListener("click", function () {
        insertBlock("@album[" + a.slug + "]");
        acpMask.hidden = true;
        flash("已插入相册卡片 ✓");
      });
      acpGrid.appendChild(row);
    });
  }

  var acpBtn = document.getElementById("album-card-btn");
  if (acpBtn) acpBtn.addEventListener("click", function () {
    if (!acpMask) return;
    acpMask.hidden = false;
    if (albumCache) { acpRender(albumCache); return; }
    acpGrid.innerHTML = '<p class="muted" style="padding:10px;">加载中…</p>';
    fetch(LIST_URL, { credentials: "same-origin" })
      .then(function (r) { return r.json(); })
      .then(function (d) { albumCache = (d && d.items) || []; acpRender(albumCache); })
      .catch(function () { acpGrid.innerHTML = '<p class="muted">加载失败，请重试</p>'; });
  });
  var acpClose = document.getElementById("acp-close");
  if (acpClose) acpClose.addEventListener("click", function () { acpMask.hidden = true; });
  if (acpMask) acpMask.addEventListener("click", function (e) {
    if (e.target === acpMask) acpMask.hidden = true;
  });

  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape") {
      if (ampMask) ampMask.hidden = true;
      if (acpMask) acpMask.hidden = true;
    }
  });
})();
