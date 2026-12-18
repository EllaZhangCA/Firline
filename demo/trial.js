(() => {
  const worker = new Worker('./worker.js');
  let call = 0;
  const messages = new Map();
  worker.onmessage = ({ data: { id, error, result } }) => {
    const request = messages.get(id);
    if (!request) return;
    clearTimeout(request.timer);
    messages.delete(id);
    if (error) request.reject(Error(error));
    else request.resolve(result);
  };
  window.firlinePreview = (...args) => new Promise((resolve, reject) => {
    const id = ++call;
    const timer = setTimeout(() => {
      messages.delete(id);
      reject(Error('Slow connection. Retry or open the local version.'));
    }, 45000);
    messages.set(id, { resolve, reject, timer });
    worker.postMessage({ id, args });
  });
})();
