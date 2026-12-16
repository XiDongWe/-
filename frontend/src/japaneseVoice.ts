// Serialize synthesis, release the dictionary after idle time, and never send text off-device.
let worker: Worker | undefined;
let idle: number;
let tail = Promise.resolve();
function releaseWorker() {
  worker?.terminate();
  worker = undefined;
}
function synthesize(text: string) {
  return new Promise<Blob>((resolve, reject) => {
    clearTimeout(idle);
    const w = (worker ??= new Worker("/voice/worker.js"));
    const timeout = window.setTimeout(fail, 30000);
    function fail() {
      clearTimeout(timeout);
      releaseWorker();
      reject(Error("本地日语合成失败，请重试或选择其他声音。"));
    }
    w.onerror = fail;
    w.onmessage = ({ data }) => {
      if (!(data instanceof Uint8Array) || data.length <= 44) return fail();
      clearTimeout(timeout);
      idle = window.setTimeout(releaseWorker, 90000);
      resolve(new Blob([data.slice()], { type: "audio/wav" }));
    };
    w.postMessage(text);
  });
}
export function japaneseVoice(text: string, active: () => boolean) {
  const job = tail.then(async () => {
    if (!active()) return;
    return synthesize(text);
  });
  tail = job.then(
    () => {},
    () => {},
  );
  return job;
}
