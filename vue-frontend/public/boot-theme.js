/* 防闪烁：在 CSS 生效前就按本地偏好 / 系统配色定好 data-theme（v7.8.0 从内联迁出，满足严格 CSP） */
(function () {
  try {
    var t = localStorage.getItem('theme');
    var dark = t === 'dark' ||
      (!t && window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches);
    if (dark) document.documentElement.setAttribute('data-theme', 'dark');
  } catch (e) {}
})();
