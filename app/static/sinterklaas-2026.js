(() => {
  const { changeAt, ignoreFrom } = document.currentScript.dataset;
  const transition = Date.parse(changeAt);
  let timer;

  function checkDate() {
    clearTimeout(timer);
    const now = Date.now();
    if (now < transition) {
      timer = setTimeout(checkDate, Math.min(transition - now, 60000));
      return;
    }
    document.removeEventListener('visibilitychange', checkDate);
    window.removeEventListener('pageshow', checkDate);
    if (!ignoreFrom || now < Date.parse(ignoreFrom)) window.location.reload();
  }

  document.addEventListener('visibilitychange', checkDate);
  window.addEventListener('pageshow', checkDate);
  checkDate();

  const motion = document.getElementById('sinterklaas-motion');
  if (motion) {
    motion.hidden = false;
    motion.addEventListener('click', () => {
      const paused = document.documentElement.classList.toggle('sinterklaas-paused');
      motion.setAttribute('aria-pressed', String(paused));
      motion.textContent = paused ? 'Animaties hervatten' : 'Animaties pauzeren';
    });
  }
})();
