"""Three camera videos from the LeLab preview API. No robot or serial API."""
import contextlib
import io
import json
import errno
import fcntl
import struct
import os
import re
import secrets
import shutil
import threading
import time
from datetime import datetime
from fractions import Fraction
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.request import urlopen

import av
from PIL import Image

APP = Path(__file__).resolve().parent
LIBRARY = Path.home() / "mediflow-teleop-videos"
LELAB = "http://127.0.0.1:8022"
CAMERAS = {"wrist": "손목", "vertical": "천장 수직", "oblique": "천장 사선"}
LOCK = threading.RLock()
SESSION = None
TOKEN = secrets.token_urlsafe(24)
QUERY = "?width=640&height=480&fps=30"
MAX_JPEG = 4 * 1024 * 1024
RESERVE = 1024 ** 3


def camera_path(role):
    if role == "vertical":
        if Path("/sys/class/video4linux/video8/name").read_text().strip() != "Astra":
            raise ValueError("천장 수직 Astra 장치를 확인하세요.")
        return "/camera-preview/8" + QUERY
    if role == "wrist":
        nodes = list(Path("/dev/v4l/by-id").glob("usb-Generic_USB_Camera_*-video-index0"))
    else:
        nodes = [p for p in Path("/dev/v4l/by-path").glob("*:1.3-video-index0")
                 if "realsense" in (Path("/sys/class/video4linux") / p.resolve().name / "name").read_text().lower()]
    if len(nodes) != 1:
        raise ValueError(CAMERAS[role] + " 카메라 매핑을 확인하세요.")
    index = int(nodes[0].resolve(strict=True).name.removeprefix("video"))
    # A zero-count request on our own fd fails with EBUSY while another V4L2
    # filehandle owns this stream. Avoid asking LeLab to replace that preview.
    fd = os.open(nodes[0], os.O_RDWR | os.O_NONBLOCK)
    try:
        request = bytearray(struct.pack("=IIIII", 0, 1, 1, 0, 0))
        fcntl.ioctl(fd, 0xC0145608, request, True)  # VIDIOC_REQBUFS, CAPTURE/MMAP
    except OSError as exc:
        if exc.errno == errno.EBUSY:
            raise ValueError(CAMERAS[role] + " 카메라 사용 중 · 별도 카메라 미리보기를 닫고 다시 누르세요.") from exc
        raise
    finally:
        os.close(fd)
    return f"/camera-preview/{index}" + QUERY


def images(role, path, stop):
    url = LELAB + path
    with urlopen(url, timeout=6) as reply:
        while not stop.is_set():
            line = reply.readline(256)
            if not line:
                raise EOFError("영상 스트림 종료")
            if line.strip() != b"--frame":
                continue
            length = 0
            for _ in range(12):
                line = reply.readline(256)
                if line == b"\r\n":
                    break
                if line.lower().startswith(b"content-length:"):
                    length = int(line.split(b":", 1)[1])
            if not 0 < length <= MAX_JPEG:
                raise ValueError("JPEG 크기 오류")
            data = reply.read(length)
            if len(data) != length:
                raise EOFError("JPEG 수신 중단")
            yield data


class Recording:
    def __init__(self):
        self.folder = LIBRARY / (datetime.now().strftime("%Y%m%d_%H%M%S_") + secrets.token_hex(3))
        self.folder.mkdir(parents=True)
        self.phase = "준비 중"
        self.stop = threading.Event()
        self.epoch = None
        self.frames = {k: 0 for k in CAMERAS}
        self.latest = {}
        self.files = []
        self.errors = []
        self.elapsed = 0
        self.gate = threading.Barrier(3, action=self.ready, timeout=12)

    def ready(self):
        self.epoch = time.monotonic()
        self.phase = "녹화 중"

    def snapshot(self):
        return dict(id=self.folder.name, phase=self.phase, frames=self.frames.copy(),
                    seconds=round(time.monotonic()-self.epoch, 1) if self.epoch and not self.stop.is_set() else self.elapsed,
                    files=list(self.files), errors=list(self.errors))

    def finish(self):
        if self.epoch and not self.stop.is_set():
            self.elapsed = round(time.monotonic() - self.epoch, 1)
        self.stop.set()

    def capture(self, role, path):
        tmp = self.folder / (role + ".partial.mp4")
        try:
            with contextlib.closing(images(role, path, self.stop)) as feed, av.open(str(tmp), "w", format="mp4") as movie:
                video = movie.add_stream("libx264", rate=15)
                video.width, video.height = 640, 480
                video.pix_fmt = "yuv420p"
                video.options = {"preset": "ultrafast", "crf": "23", "tune": "zerolatency", "threads":"1"}
                clock = Fraction(1, 1000)
                video.codec_context.time_base = clock
                last = -1
                for jpeg in feed:
                    if self.stop.is_set():
                        break
                    if self.epoch and (time.monotonic()-self.epoch)*1000-last < 65:
                        continue
                    with Image.open(io.BytesIO(jpeg)) as im:
                        if im.size != (640,480) or im.format != "JPEG":
                            raise ValueError("640×480 JPEG 필요")
                        frame = av.VideoFrame.from_image(im.convert("RGB"))
                    if last < 0:
                        self.gate.wait()
                        pts = 0
                    else:
                        pts = round((time.monotonic()-self.epoch)*1000)
                    frame.pts, frame.time_base = pts, clock
                    for packet in video.encode(frame):
                        movie.mux(packet)
                    last = pts
                    self.latest[role] = jpeg
                    self.frames[role] += 1
                    if self.frames[role] % 30 == 0 and shutil.disk_usage(self.folder).free < RESERVE:
                        raise OSError("저장 공간 1 GiB 미만")
                for packet in video.encode():
                    movie.mux(packet)
            if self.frames[role]:
                dst = self.folder / (role + ".mp4")
                os.replace(tmp, dst)
                self.files.append(role)
        except Exception as exc:
            if not isinstance(exc, threading.BrokenBarrierError) or not self.stop.is_set():
                self.errors.append(CAMERAS[role] + " · " + (str(exc) or type(exc).__name__))
            self.finish()
            self.gate.abort()

    def run(self, paths):
        workers = [threading.Thread(target=self.capture, args=(role,path)) for role,path in paths.items()]
        for worker in workers:
            worker.start()
        for worker in workers:
            worker.join()
        self.finish()
        with LOCK:
            self.phase = "저장 완료" if len(self.files)==3 and not self.errors else "녹화 미완료"
            summary = self.folder / "summary.json"
            tmp = summary.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.snapshot(), ensure_ascii=False))
            tmp.replace(summary)


def history():
    rows = []
    for path in sorted(LIBRARY.glob("*/summary.json"), reverse=True)[:12]:
        rows.append(json.loads(path.read_text()))
    return rows


class Handler(BaseHTTPRequestHandler):
    def reply(self, code, data, kind="application/json"):
        if kind == "application/json":
            data = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    def allowed(self):
        return self.client_address[0] in (HOST, CLIENT) and self.headers.get("Host")==f"{HOST}:{PORT}"

    def do_GET(self):
        if not self.allowed():
            return self.reply(403,{})
        path = self.path.split("?",1)[0]
        if path == "/":
            return self.reply(200,(APP/"index.html").read_bytes().replace(b"__TOKEN__",TOKEN.encode()),"text/html; charset=utf-8")
        if path == "/state":
            with LOCK:
                state = SESSION.snapshot() if SESSION else None
            return self.reply(200,{"session":state,"history":history()})
        if path.startswith("/preview/"):
            frame = SESSION.latest.get(path.split("/")[-1]) if SESSION else None
            return self.reply(200,frame,"image/jpeg") if frame else self.reply(404,{})
        match = re.fullmatch(r"/video/(\d{8}_\d{6}_[0-9a-f]{6})/(wrist|vertical|oblique)\.mp4",path)
        if match:
            name, role = match.groups()
            file = LIBRARY/name/(role+".mp4")
            if file.is_file():
                with file.open("rb") as stream:
                    self.send_response(200)
                    self.send_header("Content-Type","video/mp4")
                    self.send_header("Content-Disposition", f'attachment; filename="{name}_{role}.mp4"')
                    self.send_header("Content-Length",str(os.fstat(stream.fileno()).st_size))
                    self.end_headers()
                    shutil.copyfileobj(stream,self.wfile)
                    return
        self.reply(404,{})

    def do_POST(self):
        global SESSION
        if not self.allowed() or self.headers.get("Origin")!=f"http://{HOST}:{PORT}" or not secrets.compare_digest(self.headers.get("X-Recorder-Token",""),TOKEN):
            return self.reply(403,{})
        with LOCK:
            busy = SESSION and SESSION.phase in ("준비 중","녹화 중","저장 중")
            if self.path=="/stop" and busy:
                SESSION.finish()
                SESSION.gate.abort()
                SESSION.phase="저장 중"
            elif self.path=="/start" and not busy:
                try:
                    if shutil.disk_usage(LIBRARY).free < RESERVE:
                        raise OSError("저장 공간이 부족합니다.")
                    for endpoint,key in [("recording-status","recording_active"),("inference-status","inference_active")]:
                        with urlopen(LELAB+"/"+endpoint,timeout=3) as reply:
                            if json.load(reply)[key]:
                                raise ValueError("LeLab 데이터셋 녹화 또는 정책 실행 중입니다.")
                    paths={role:camera_path(role) for role in CAMERAS}
                    SESSION=Recording()
                    threading.Thread(target=SESSION.run,args=(paths,)).start()
                except Exception as exc:
                    return self.reply(409,{"error":str(exc)})
            else:
                return self.reply(409,{"error":"녹화 상태가 변경됐습니다."})
        self.reply(200,{})


if __name__=="__main__":
    site=json.loads((APP/"site.local.json").read_text())
    HOST, CLIENT, PORT=site["jetson_address"],site["operator_address"],8770
    LIBRARY.mkdir(parents=True,exist_ok=True)
    ThreadingHTTPServer((HOST,PORT),Handler).serve_forever()
