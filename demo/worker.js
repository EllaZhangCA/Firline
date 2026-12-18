// The interpreter, snapshot and simulated station live in this tab's worker.
const cdn = 'https://cdn.jsdelivr.net/pyodide/v0.29.3/full/';
async function start() {
  const payload = fetch('./dispatch.zip').then((response) => {
    if (!response.ok) throw Error('Snapshot not found');
    return response.arrayBuffer();
  });
  importScripts(cdn + 'pyodide.js');
  const python = await loadPyodide({ indexURL: cdn });
  python.unpackArchive(await payload, 'zip');
  return python.runPython('from trial import request\nrequest');
}
let ready;
self.onmessage = async ({ data: { id, args } }) => {
  try {
    const request = await (ready ||= start());
    self.postMessage({ id, result: JSON.parse(request(JSON.stringify(args))) });
  } catch (error) {
    console.error(error);
    self.postMessage({ id, error: 'Could not load the snapshot. Reload this tab or run Firline locally.' });
  }
};
