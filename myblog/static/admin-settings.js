/* 站点设置：slug 模式/模板实时预览（v7.8.0 从模板内联迁出） */
  (function () {
    var mode = document.getElementById('slugMode');
    var tpl = document.getElementById('slugTemplate');
    var prev = document.getElementById('slugPreview');
    var PRESETS = {
      'title': '{slug}', 'slug-date': '{slug}-{date}', 'id': 'post-{id}',
      'date-slug': '{date}-{slug}', 'category-slug': '{category}-{slug}'
    };
    function update() {
      var m = mode.value;
      var xhr = new XMLHttpRequest();
      xhr.open('GET', '/admin/api/slug-preview?title=' + encodeURIComponent('我的第一篇技术笔记') + '&mode=' + encodeURIComponent(m) + '&tpl=' + encodeURIComponent(tpl.value), true);
      xhr.onreadystatechange = function () {
        if (xhr.readyState === 4 && xhr.status === 200) {
          try { var d = JSON.parse(xhr.responseText); prev.textContent = d.slug || '(空)'; }
          catch (e) { prev.textContent = '(解析失败)'; }
        }
      };
      xhr.send();
    }
    mode.addEventListener('change', update);
    tpl.addEventListener('input', update);
    update();
  })();
