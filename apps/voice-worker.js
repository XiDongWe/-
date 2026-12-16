// Classic worker, built against the pinned Emscripten runtime in prepare_voice.py.
async function bytes(file) {
  const r = await fetch(file);
  if (!r.ok) throw Error(file);
  return new Uint8Array(await r.arrayBuffer());
}
var Module = {
  noInitialRun: true,
  noExitRuntime: true,
  printErr: console.warn,
};
const ready = (async () => {
  Module.wasmBinary = await bytes("open_jtalk.wasm");
  await new Promise((resolve, reject) => {
    Module.onRuntimeInitialized = resolve;
    Module.onAbort = reject;
    importScripts("engine.js");
  });
  for (const file of [
    "char.bin",
    "matrix.bin",
    "unk.dic",
    "mei_normal.htsvoice",
    "sys.dic",
  ]) {
    FS.writeFile("/" + file, await bytes(file), { canOwn: true });
  }
})();
self.onmessage = async ({ data }) => {
  try {
    await ready;
    FS.writeFile("/in.txt", data.replace(/[\r\n]+/g, " ") + "\n");
    try {
      FS.unlink("/out.wav");
    } catch {}
    const sp = stackSave();
    try {
      callMain([
        "-x",
        "/",
        "-m",
        "/mei_normal.htsvoice",
        "-ow",
        "/out.wav",
        "/in.txt",
      ]);
    } finally {
      stackRestore(sp);
    }
    const dataOut = FS.readFile("/out.wav");
    if (dataOut.length <= 44) throw Error("empty");
    postMessage(dataOut, [dataOut.buffer]);
  } catch (e) {
    postMessage({ error: String(e) });
  }
};
