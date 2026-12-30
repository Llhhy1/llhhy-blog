/* AI 摘要：任务进度轮询（v7.8.0 从模板内联迁出；task_id/url 由 #page-data JSON 块传入） */
  (function () {
    var DATA = JSON.parse(document.getElementById('page-data').textContent || '{}');
    var tid = DATA.task_id;
    var msg = document.getElementById('ai-task-msg');
    if (!tid || !msg) { return; }
    var url = String(DATA.url || '').replace('__TID__', encodeURIComponent(tid));
    var rounds = 0;
    var timer = setInterval(function () {
      rounds += 1;
      if (rounds > 100) {
        clearInterval(timer);
        msg.textContent = '⚠️ 轮询超时（任务可能仍在进行），请刷新页面确认结果。';
        return;
      }
      fetch(url, { headers: { 'Accept': 'application/json' }, credentials: 'same-origin' })
        .then(function (r) { return r.json(); })
        .then(function (d) {
          if (d.state === 'done') {
            clearInterval(timer);
            msg.textContent = '✅ 生成完成，正在刷新结果…';
            setTimeout(function () { window.location.href = window.location.pathname; }, 800);
          } else if (d.state === 'error') {
            clearInterval(timer);
            msg.textContent = '❌ 任务失败：' + (d.error || d.message || '未知错误');
          } else if (d.state === 'unknown') {
            clearInterval(timer);
            msg.textContent = '⚠️ 任务状态已过期或不存在，请刷新页面确认结果。';
          } else {
            msg.textContent = '进行中…（' + (d.message || '') + '）';
          }
        })
        .catch(function () { /* 网络抖动：下一轮继续 */ });
    }, 3000);
  })();
