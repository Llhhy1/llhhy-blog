/* SEO 管理：自检 / 推送状态轮询 / sitemap·robots 预览（v7.8.0 从模板内联迁出；URL 由 #page-data JSON 块传入） */
(function () {
  var DATA = JSON.parse(document.getElementById('page-data').textContent || '{}');
    // 三种判定结果 → 中文（v3.19.1：出口 3b 起「不给内容」是 404，不再是 SPA）
    function outcomeLabel(v) {
      if (v === 'shell') return '可索引壳页';
      if (v === 'noindex') return '可读但不索引';
      return '不给内容（404）';
    }

    function clearNode(el) {
      while (el.firstChild) el.removeChild(el.firstChild);
    }

    function runSelfCheck() {
      var out = document.getElementById('selfcheck-out');
      var loading = document.createElement('span');
      loading.className = 'field-hint';
      loading.textContent = '运行中…';
      clearNode(out);
      out.appendChild(loading);
      fetch(DATA.selfcheck, {credentials: 'same-origin'})
        .then(function (r) { return r.json(); })
        .then(function (d) {
          // 用 DOM 构造 + textContent 写入，**不拼 innerHTML**：
          // 服务端返回的 label / reason 一律当纯文本，杜绝注入面。
          var table = document.createElement('table');
          table.className = 'admin-table';
          table.style.marginTop = '8px';
          var thead = document.createElement('thead');
          var hr = document.createElement('tr');
          ['身份', '期望', '实际', '结果'].forEach(function (t) {
            var th = document.createElement('th');
            th.textContent = t;
            hr.appendChild(th);
          });
          thead.appendChild(hr);
          table.appendChild(thead);
          var tbody = document.createElement('tbody');
          (d.checks || []).forEach(function (c) {
            var tr = document.createElement('tr');
            [c.label, outcomeLabel(c.expect), outcomeLabel(c.got)].forEach(function (t) {
              var td = document.createElement('td');
              td.textContent = t;
              tr.appendChild(td);
            });
            var td4 = document.createElement('td');
            var span = document.createElement('span');
            span.className = c.ok ? 'tag tag-up' : 'tag tag-down';
            span.textContent = c.ok ? '✓ 正确' : '✗ 不符';
            td4.appendChild(span);
            tr.appendChild(td4);
            tbody.appendChild(tr);
          });
          table.appendChild(tbody);

          clearNode(out);
          if (!d.configured) {
            var p1 = document.createElement('p');
            p1.className = 'empty-tip';
            p1.textContent = '⚠️ site_url 未配置，先填了再测。';
            out.appendChild(p1);
          } else if (!d.all_ok) {
            var p2 = document.createElement('p');
            p2.className = 'empty-tip';
            p2.textContent = '⚠️ 有身份判定不符。「真人」两行若显示「可索引壳页」= 会误伤真人；'
              + '任何一行若是 3xx = 会与 nginx 组成 302 环。都必须先修再上线。';
            out.appendChild(p2);
          }
          out.appendChild(table);
        })
        .catch(function (e) {
          var sp = document.createElement('span');
          sp.className = 'empty-tip';
          sp.textContent = '自检失败：' + e;
          clearNode(out);
          out.appendChild(sp);
        });
    }

    function loadPreview(kind) {
      var out = document.getElementById('preview-out');
      out.textContent = '加载中…';
      fetch(DATA.preview + '?kind=' + encodeURIComponent(kind), {credentials: 'same-origin'})
        .then(function (r) { return r.json(); })
        .then(function (d) { out.textContent = d.error || d.body; })
        .catch(function (e) { out.textContent = '加载失败：' + e; });
    }

    function refreshStatus() {
      fetch(DATA.status, {credentials: 'same-origin'})
        .then(function (r) { return r.json(); })
        .then(function (d) {
          var c = d.counts || {};
          var s = '排队 ' + (c.pending || 0) + ' · 成功 ' + (c.ok || 0)
                + ' · 失败 ' + (c.fail || 0) + ' · 配额 ' + (c.quota || 0);
          if (d.quota) s += ' · 百度剩余配额 ' + d.quota;
          document.getElementById('push-counts').textContent = s;
        })
        .catch(function () {});
    }
    refreshStatus();
    // 有排队中的任务时自动刷新几次，避免用户手动点
    (function () {
      var n = 0, t = setInterval(function () {
        refreshStatus(); n++;
        if (n >= 6) clearInterval(t);
      }, 3000);
    })();
  /* 按钮事件绑定（原内联 onclick="runSelfCheck()" 等） */
  var sc = document.getElementById('btn-selfcheck');
  if (sc) sc.addEventListener('click', runSelfCheck);
  var rs = document.getElementById('btn-refresh-status');
  if (rs) rs.addEventListener('click', refreshStatus);
  var pv1 = document.getElementById('btn-preview-sitemap');
  if (pv1) pv1.addEventListener('click', function () { loadPreview('sitemap'); });
  var pv2 = document.getElementById('btn-preview-robots');
  if (pv2) pv2.addEventListener('click', function () { loadPreview('robots'); });
})();
