// The desktop host accepts only messages from its embedded document.
// Both stores return the same keys, cursor order and serialized record shape.
const desktop = location.href === "https://safetriage.invalid/app.html" && !!window.chrome?.webview;
const adapterName = desktop ? "SQLite · 当前 Windows 账号" : "IndexedDB · 当前浏览器";
const archiveDB = (() => {
  let counter = 0,
    opening = null;
  const pending = new Map();
  const problem = () => new Error("无法读写本机数据库，请检查空间与权限。可用导出功能另存文件。");
  if (desktop)
    window.chrome.webview.addEventListener("message", (e) => {
      const { id, ok, value } = e.data,
        job = pending.get(id);
      if (!job) return;
      clearTimeout(job.timer);
      pending.delete(id);
      if (ok) job.resolve(value);
      else job.reject(problem());
    });
  function open() {
    if (!opening)
      opening = new Promise((resolve, reject) => {
        const req = indexedDB.open("SafeTriage.archive", 1);
        req.onupgradeneeded = () => {
          for (const name of ["history", "batch"])
            req.result.createObjectStore(name, { keyPath: "key", autoIncrement: true });
        };
        req.onerror = req.onblocked = () => {
          opening = null;
          reject(problem());
        };
        req.onsuccess = () => {
          const db = req.result;
          db.onversionchange = () => {
            db.close();
            opening = null;
          };
          resolve(db);
        };
      });
    return opening;
  }
  async function request(op, kind, key = 0, meta = "", body = "") {
    if (desktop)
      return new Promise((resolve, reject) => {
        const id = ++counter;
        const timer = setTimeout(() => {
          pending.delete(id);
          reject(new Error("桌面端未及时回应，请刷新记录后再试。"));
        }, 15000);
        pending.set(id, { resolve, reject, timer });
        window.chrome.webview.postMessage({ id, op, kind, key, meta, body });
      });
    const db = await open();
    return new Promise((resolve, reject) => {
      const tx = db.transaction(kind, ["add", "delete"].includes(op) ? "readwrite" : "readonly");
      const store = tx.objectStore(kind);
      let value;
      if (op === "list") {
        const cursor = store.openCursor(key ? IDBKeyRange.upperBound(key, true) : null, "prev");
        value = [];
        cursor.onsuccess = () => {
          const c = cursor.result;
          if (!c) return;
          value.push({ key: c.key, meta: c.value.meta });
          if (value.length < 26) c.continue();
        };
      } else {
        const req =
          op === "add" ? store.add({ meta, body }) : op === "get" ? store.get(key) : store.delete(key);
        req.onsuccess = () => {
          value = op === "get" ? req.result?.body : op === "add" ? req.result : true;
        };
      }
      tx.oncomplete = () => (value === undefined ? reject(problem()) : resolve(value));
      tx.onerror = tx.onabort = () => reject(problem());
    });
  }
  return {
    add: (kind, meta, body) => {
      const content = JSON.stringify(body);
      if (content.length > 4000000) throw new Error("记录过大，请拆成小批次。");
      return request("add", kind, 0, JSON.stringify(meta), content);
    },
    get: async (kind, key) => JSON.parse(await request("get", kind, key)),
    list: async (kind, key) =>
      (await request("list", kind, key)).map((r) => ({ key: r.key, ...JSON.parse(r.meta) })),
    remove: (kind, key) => request("delete", kind, key),
  };
})();
async function desktopSelfTest() {
  try {
    if (!desktop || !$("tl") || info(builtins.find((x) => x.id === "LAB-14")).first !== 2) throw Error();
    const n = await archiveDB.add("history", { title: "selftest" }, { test: "例 🟦" });
    const r = await archiveDB.get("history", n);
    const s = await archiveDB.list("history", 0);
    if (r.test !== "例 🟦" || s[0].key !== n || !(await archiveDB.remove("history", n))) throw Error();
    window.chrome.webview.postMessage("check-ok");
  } catch {
    window.chrome.webview.postMessage("check-fail");
  }
}
