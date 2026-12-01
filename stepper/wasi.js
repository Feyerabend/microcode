// wasi.js: just enough of WASI (preview 1) to run micro.c, compiled with
// clang --target=wasm32-wasip1, in Node.js or a web browser.
//
// Files are read through a function the caller gives: readFile(path)
// returns the bytes, or null if there is no such file. Nothing is written
// but standard output and standard error, which go to the caller's
// functions out(bytes) and err(bytes). One directory, ".", is preopened.
//
//     const code = await runWasi(wasmBytes, ["micro", "-t", "x.hex"],
//                                { readFile, out, err });

export class Exit {
  constructor(code) { this.code = code; }
}

const ESUCCESS = 0, EBADF = 8, EINVAL = 28, ENOENT = 44;
const PREOPEN = 3;

export async function runWasi(wasmBytes, args, { readFile, out, err }) {
  let memory;
  const view = () => new DataView(memory.buffer);
  const bytes = () => new Uint8Array(memory.buffer);
  const enc = new TextEncoder(), dec = new TextDecoder();
  const argv = args.map((a) => enc.encode(a + "\0"));
  const files = new Map();                 // fd -> { data, pos }
  let nextFd = 4;

  const iovecs = (ptr, n) => {
    const v = view(), list = [];
    for (let i = 0; i < n; i++)
      list.push([v.getUint32(ptr + 8 * i, true), v.getUint32(ptr + 8 * i + 4, true)]);
    return list;
  };

  const wasi = {
    args_sizes_get(countPtr, sizePtr) {
      view().setUint32(countPtr, argv.length, true);
      view().setUint32(sizePtr, argv.reduce((n, a) => n + a.length, 0), true);
      return ESUCCESS;
    },
    args_get(argvPtr, bufPtr) {
      for (const a of argv) {
        view().setUint32(argvPtr, bufPtr, true);
        bytes().set(a, bufPtr);
        argvPtr += 4;
        bufPtr += a.length;
      }
      return ESUCCESS;
    },
    clock_time_get(id, precision, timePtr) {
      view().setBigUint64(timePtr, 0n, true);
      return ESUCCESS;
    },
    fd_prestat_get(fd, ptr) {
      if (fd !== PREOPEN) return EBADF;
      view().setUint32(ptr, 0, true);       // a directory
      view().setUint32(ptr + 4, 1, true);   // its name, ".", is 1 byte
      return ESUCCESS;
    },
    fd_prestat_dir_name(fd, ptr, len) {
      if (fd !== PREOPEN) return EBADF;
      bytes().set(enc.encode(".").subarray(0, len), ptr);
      return ESUCCESS;
    },
    fd_fdstat_get(fd, ptr) {
      const type = fd <= 2 ? 2 : fd === PREOPEN ? 3 : files.has(fd) ? 4 : -1;
      if (type < 0) return EBADF;
      const v = view();
      v.setUint8(ptr, type);
      v.setUint16(ptr + 2, 0, true);
      v.setBigUint64(ptr + 8, 0xffffffffffffffffn, true);
      v.setBigUint64(ptr + 16, 0xffffffffffffffffn, true);
      return ESUCCESS;
    },
    fd_fdstat_set_flags() { return ESUCCESS; },
    path_open(dirFd, dirFlags, pathPtr, pathLen, oflags, rightsBase, rightsInh, fdFlags, fdPtr) {
      if (dirFd !== PREOPEN) return EBADF;
      let path = dec.decode(bytes().subarray(pathPtr, pathPtr + pathLen));
      path = path.replace(/^(\.\/)+/, "");
      if (oflags & 1) return EINVAL;        // no creating files
      const data = readFile(path);
      if (!data) return ENOENT;
      const fd = nextFd++;
      files.set(fd, { data, pos: 0 });
      view().setUint32(fdPtr, fd, true);
      return ESUCCESS;
    },
    fd_read(fd, iovs, n, nreadPtr) {
      const f = files.get(fd);
      if (!f) return fd === 0 ? (view().setUint32(nreadPtr, 0, true), ESUCCESS) : EBADF;
      let total = 0;
      for (const [ptr, len] of iovecs(iovs, n)) {
        const chunk = f.data.subarray(f.pos, f.pos + len);
        bytes().set(chunk, ptr);
        f.pos += chunk.length;
        total += chunk.length;
        if (chunk.length < len) break;
      }
      view().setUint32(nreadPtr, total, true);
      return ESUCCESS;
    },
    fd_seek(fd, offset, whence, newPtr) {
      const f = files.get(fd);
      if (!f) return EBADF;
      const base = whence === 0 ? 0 : whence === 1 ? f.pos : f.data.length;
      f.pos = Math.max(0, base + Number(offset));
      view().setBigUint64(newPtr, BigInt(f.pos), true);
      return ESUCCESS;
    },
    fd_write(fd, iovs, n, nwrittenPtr) {
      if (fd !== 1 && fd !== 2) return EBADF;
      let total = 0;
      for (const [ptr, len] of iovecs(iovs, n)) {
        const chunk = bytes().slice(ptr, ptr + len);
        (fd === 1 ? out : err)(chunk);
        total += len;
      }
      view().setUint32(nwrittenPtr, total, true);
      return ESUCCESS;
    },
    fd_close(fd) {
      files.delete(fd);
      return ESUCCESS;
    },
    proc_exit(code) { throw new Exit(code); },
  };

  const { instance } = await WebAssembly.instantiate(wasmBytes, { wasi_snapshot_preview1: wasi });
  memory = instance.exports.memory;
  try {
    instance.exports._start();
  } catch (e) {
    if (e instanceof Exit) return e.code;
    throw e;
  }
  return 0;
}
