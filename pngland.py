"""A frame's PNG, landed behind the render: Blender writes it uncompressed (quick, the GPU waits for it), and a
thread of its own packs it as Blender would (the same pixels: each row filtered the way that packs it best, as
libpng picks, then deflated at zlib level 1, as Blender's compression 15) and only then gives it its own name, with
its fingerprint beside it. Every chunk but the image data is kept as Blender wrote it (colour space, the stamp).

Whole or not at all, as before: the packed file is written under a hidden name and takes the frame's own with
os.replace, so a run that is killed leaves no half a frame under it (only hidden .part files, as before). The
fingerprint the frame had goes before its PNG is replaced, and the new one is written only once its PNG is there,
with the digest of the PNG's bytes as they were written (so a sidecar never stands beside another picture: a run
killed between the two leaves a frame without one, and two runs on one frame leave a sidecar that does not match). "Saved as" is printed then too, so the render scripts go on
after the last frame that is really there. wait(): every frame handed over, landed (at the end of the run)."""
import os
import queue
import re
import struct
import threading
import zlib

import numpy as np

LEVEL = 1   # Blender's PNG at compression 15 (scene.render.image_settings) is deflated at zlib level 1


def chunks(b):
    """A PNG's chunks: (type, data, the chunk's bytes as they are)."""
    assert b[:8] == b"\x89PNG\r\n\x1a\n", "not a PNG"
    i, out = 8, []
    while i < len(b):
        n, = struct.unpack(">I", b[i:i + 4])
        out.append((b[i + 4:i + 8], b[i + 8:i + 8 + n], b[i:i + 12 + n]))
        i += 12 + n
    return out


def chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)


def pack_rows(raw, h, row, bpp):
    """Unfiltered rows (filter byte 0 each) filtered row by row the way that packs best: of none, sub, up, average
    and Paeth, the one whose bytes, as signed, add up the least (libpng's own choice)."""
    x = np.frombuffer(raw, np.uint8).reshape(h, 1 + row)
    if np.any(x[:, 0]):
        return None   # (rows Blender filtered already: left as they are)
    x = x[:, 1:].astype(np.int16)
    a = np.zeros_like(x)
    a[:, bpp:] = x[:, :-bpp]          # left
    b = np.zeros_like(x)
    b[1:] = x[:-1]                    # up
    c = np.zeros_like(x)
    c[1:, bpp:] = x[:-1, :-bpp]       # up left
    p = a + b - c
    pa, pb, pc = np.abs(p - a), np.abs(p - b), np.abs(p - c)
    paeth = np.where((pa <= pb) & (pa <= pc), a, np.where(pb <= pc, b, c))
    cand = np.stack([x, x - a, x - b, x - ((a + b) >> 1), x - paeth]).astype(np.uint8)   # (wraps mod 256)
    score = np.minimum(cand, 256 - cand.astype(np.int16)).sum(axis=2)   # |signed byte|, per filter and row
    best = np.argmin(score, axis=0)
    rows = cand[best, np.arange(h)]
    return np.concatenate([best.astype(np.uint8)[:, None], rows], axis=1).tobytes()


def repack(src, dst):
    """src (a PNG Blender wrote uncompressed) to dst, packed; the same pixels and every other chunk as it was."""
    with open(src, "rb") as fh:
        cs = chunks(fh.read())
    ihdr = next(d for k, d, _ in cs if k == b"IHDR")
    w, h, depth, ctype, _, _, interlace = struct.unpack(">IIBBBBB", ihdr)
    chans = {0: 1, 2: 3, 4: 2, 6: 4}.get(ctype)
    raw = zlib.decompress(b"".join(d for k, d, _ in cs if k == b"IDAT"))
    rows = None
    if chans and not interlace and depth in (8, 16):
        bpp = chans * depth // 8
        rows = pack_rows(raw, h, w * bpp, bpp)
    data = zlib.compress(rows if rows is not None else raw, LEVEL)
    out, put = [b"\x89PNG\r\n\x1a\n"], False
    for k, d, whole in cs:
        if k == b"IDAT":
            if not put:
                out.append(chunk(b"IDAT", data))
                put = True
        else:
            out.append(whole)
    out = b"".join(out)
    with open(dst, "wb") as fh:
        fh.write(out)
    return out


def _rm(path):
    try:
        os.remove(path)
    except OSError:
        pass


PART = re.compile(r"^\..+\.(\d+)\.part(\.packed)?\.png$|^\..+\.fp\.(\d+)\.part$")


def sweep(folder, say=print):
    """The hidden parts in folder that a run which is gone left behind (killed: a GPU reset, the timeout, SIGKILL,
    where atexit does not run; or a disk that was full): a frame's uncompressed PNG (.f_NNNN.PID.part.png), its
    half-packed copy (.part.packed.png) or a sidecar's (.f_NNNN.fp.PID.part). Only those of a process that is no
    longer there: a run beside this one into the same folder keeps its own. Their frames render again in any case
    (none has its own name). Returns how many went."""
    n = 0
    try:
        names = os.listdir(folder)
    except OSError:
        return 0
    for name in names:
        m = PART.match(name)
        if not m:
            continue
        pid = int(m.group(1) or m.group(3))
        if pid == os.getpid():
            continue
        try:
            os.kill(pid, 0)
            continue                  # (still running)
        except ProcessLookupError:
            pass
        except OSError:
            continue                  # (there, someone else's)
        _rm(os.path.join(folder, name))
        n += 1
    if n:
        say(f"pngland: {n} part(s) left by runs that are gone removed from '{folder}'", flush=True)
    return n


class Failed(RuntimeError):
    """A frame that could not be landed (a full disk, an error reading or writing): the run stops, not on in vain."""


class Lander:
    """One thread, the frames in the order handed over: pack, give the frame its name, then its fingerprint.
    A frame that cannot land (its PNG, or its fingerprint, cannot be written) is told in the log and its parts go;
    the thread goes on with the frames after it, but land() and wait() raise Failed from then on, so the run stops
    with an error (and no "Saved as" for that frame: the render scripts go on from the last frame really there)."""

    def __init__(self, write_fp, forget_fp, say=print, digest=None):
        """write_fp(path, fp, digest), forget_fp(path); digest(data=...): a PNG's digest, as write_fp takes it."""
        self.jobs = queue.Queue()
        self.digest = digest
        self.write_fp, self.forget_fp, self.say = write_fp, forget_fp, say
        self.failed = []
        self.thread = threading.Thread(target=self.run, name="pngland", daemon=True)   # (atexit: wait())
        self.thread.start()

    def check(self):
        if self.failed:
            raise Failed(f"pngland: {len(self.failed)} frame(s) not landed: " + ", ".join(self.failed))

    def land(self, part, path, fp, recorded):
        """part: the uncompressed PNG; path: its own name; fp: its fingerprint, or None (the one it had goes in
        any case; recorded: whether one was taken, kept for the callers)."""
        if not self.thread.is_alive() and not self.failed:
            self.failed.append(f"{path} (the thread is gone)")
        if self.failed:
            _rm(part)
            self.check()
        self.jobs.put((part, path, fp, recorded))

    def run(self):
        while True:
            job = self.jobs.get()
            try:
                if job is None:
                    return
                self._land(*job)
            except Exception as e:
                part, path = job[0], job[1]
                _rm(part)
                _rm(part[:-4] + ".packed.png")
                self.failed.append(path)
                self.say(f"pngland: cannot land '{path}' ({e!r}): not saved", flush=True)
            finally:
                self.jobs.task_done()

    def _land(self, part, path, fp, recorded):
        packed = part[:-4] + ".packed.png"
        self.forget_fp(path)   # (first: never the old picture's sidecar beside the new picture)
        try:
            data = repack(part, packed)
            os.replace(packed, path)
        except Exception as e:   # (the frame as Blender wrote it, uncompressed: the same pixels)
            self.say(f"pngland: cannot pack '{path}' ({e!r}): left uncompressed", flush=True)
            _rm(packed)
            with open(part, "rb") as fh:
                data = fh.read()
            os.replace(part, path)
        else:
            _rm(part)
        if fp:
            self.write_fp(path, fp, self.digest(data=data) if self.digest else None)
        self.say(f"Saved as: '{path}'", flush=True)

    def wait(self, strict=True):
        """Every frame handed over, landed, and the thread ended. strict: raise Failed if any frame did not land."""
        if self.thread.is_alive():
            self.jobs.put(None)
            self.thread.join()
        if strict:
            self.check()
