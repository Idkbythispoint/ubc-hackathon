"""hmi_server.py - the driver display. Standard library only.

    python hmi_server.py                       open http://localhost:8765 and pick a lap on the screen
    python hmi_server.py path/to/lap.csv       same, with that file selected (press Space or Start to play)
    python hmi_server.py path/to/lap.csv --autostart

It feeds the chosen telemetry file row by row, in real time, into the submitted step(telemetry, track)
(solution/team_submission.py, loaded fresh for every playback, untouched) and pushes one frame per row to the
screen. Every frame is scheduled against the wall clock from the file's own time_s column, so nothing drifts,
and the lateness of every frame is measured, shown on the screen and written to logs/.

Options: --port 8765  --host 127.0.0.1 (use 0.0.0.0 to show the screen on a tablet or phone on the same network)
         --total-laps 22  --speed 1.0  --strategy path/to/team_submission.py
"""
import argparse, csv, glob, json, os, queue, socket, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

import hmi_core as hc

LOG_DIR = os.path.join(hc.HERE, "logs")


class Hub:
    """Fan-out of events to every connected screen."""

    def __init__(self):
        self.lock = threading.Lock()
        self.clients = set()
        self.last_meta = None

    def add(self):
        q = queue.Queue(maxsize=4000)
        with self.lock:
            self.clients.add(q)
            if self.last_meta:
                q.put(self.last_meta)
        return q

    def remove(self, q):
        with self.lock:
            self.clients.discard(q)

    def send(self, event, data):
        msg = "event: %s\ndata: %s\n\n" % (event, json.dumps(data, separators=(",", ":")))
        with self.lock:
            if event == "meta":
                self.last_meta = msg
            for q in list(self.clients):
                try:
                    q.put_nowait(msg)
                except queue.Full:
                    self.clients.discard(q)


def runs(flags):
    out, start = [], None
    for i, f in enumerate(list(flags) + [0]):
        if f and start is None:
            start = i
        elif not f and start is not None:
            out.append([start, i - 1]); start = None
    return out


class Player(threading.Thread):
    def __init__(self, hub, path, args, track):
        super().__init__(daemon=True)
        self.hub, self.path, self.args, self.track = hub, path, args, track
        self.stop_flag = threading.Event()
        self.summary = None

    def run(self):
        hub, a = self.hub, self.args
        rows = hc.load_rows(self.path)
        if not rows:
            hub.send("error", {"message": "no telemetry rows in " + os.path.basename(self.path)}); return
        step = hc.fresh_step(a.strategy)
        disp = hc.Display(track=self.track)
        t0_file = hc._num(rows[0].get("time_s"), 0.0)
        n = len(rows)
        duration = hc._num(rows[-1].get("time_s"), 0.0) - t0_file
        hub.send("meta", {"file": os.path.basename(self.path), "frames": n, "duration_s": round(duration, 1),
                          "total_laps": a.total_laps, "speed": a.speed, "strategy": os.path.basename(a.strategy),
                          "track_len": len(self.track),
                          "tight": runs([r["corner_radius_m"] < 40.0 for r in self.track]),
                          "zones": runs([r["braking_zone"] > 0 for r in self.track])})
        start = time.perf_counter() + 0.6          # short lead-in so every screen has the file header
        log = []
        late_max = step_max = 0.0
        late_sum = 0.0
        over = 0
        pulses = bad = 0
        prev_lamp = 0
        for i, row in enumerate(rows):
            tel = hc.telemetry_packet(row, a.total_laps)
            target = start + (tel["time_s"] - t0_file) / a.speed
            while True:
                rem = target - time.perf_counter()
                if rem <= 0 or self.stop_flag.is_set():
                    break
                time.sleep(rem - 0.002 if rem > 0.004 else 0)     # sleep most of it, spin the last 2 ms
            if self.stop_flag.is_set():
                hub.send("stopped", {"frame": i}); return
            trk = hc.track_context(self.track, tel["lap_distance_m"])
            t1 = time.perf_counter()
            out = step(tel, trk) or {}
            step_ms = (time.perf_counter() - t1) * 1000.0
            d = disp.update(tel, trk, out)
            late = (time.perf_counter() - target) * 1000.0
            late_max = max(late_max, late); late_sum += late; step_max = max(step_max, step_ms)
            over += late > 20.0
            pulses += d["lamp"] and not prev_lamp
            bad += bool(d["lamp"] and (tel["brake_pct"] > 0 or trk["corner_radius_m"] < 40.0))
            prev_lamp = d["lamp"]
            frame = {"i": i, "n": n, "t": round(tel["time_s"] - t0_file, 1), "lap": tel["lap"],
                     "dist": round(tel["lap_distance_m"], 1), "speed": round(tel["speed_kmh"], 1),
                     "thr": round(tel["throttle_pct"]), "brake": round(tel["brake_pct"], 1),
                     "v": round(tel["bus_voltage_v"], 1), "soc": round(tel["soc_pct"], 2),
                     "radius": round(min(trk["corner_radius_m"], 9999.0)), "dnb": round(trk["dist_to_next_brake_m"]),
                     "step_ms": round(step_ms, 3), "late_ms": round(late, 2), "late_max": round(late_max, 2),
                     "ts": round(time.time() * 1000.0, 1)}
            frame.update(d)
            hub.send("frame", frame)
            log.append([i, tel["time_s"], tel["lap_distance_m"], tel["brake_pct"], trk["corner_radius_m"], d["cue"],
                        d["reason"], d["lamp"], d["block"], d["ready"], d["low_soc"], d["v_level"],
                        round(step_ms, 4), round(late, 3)])
        self.summary = {"file": os.path.basename(self.path), "frames": n, "frames_sent": len(log),
                        "late_max_ms": round(late_max, 2), "late_mean_ms": round(late_sum / n, 3),
                        "frames_over_20ms_late": int(over), "step_max_ms": round(step_max, 3),
                        "lamp_pulses": int(pulses), "lamp_while_brake_or_tight": int(bad)}
        os.makedirs(LOG_DIR, exist_ok=True)
        stamp = time.strftime("%Y%m%d_%H%M%S")
        name = os.path.join(LOG_DIR, "%s_%s.csv" % (stamp, os.path.splitext(os.path.basename(self.path))[0]))
        with open(name, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["frame", "time_s", "lap_distance_m", "brake_pct", "corner_radius_m", "strategy_cue", "cue_reason",
                        "lamp", "lamp_blocked_by", "count_in", "low_charge", "voltage_level", "step_ms", "late_ms"])
            w.writerows(log)
        self.summary["log"] = os.path.relpath(name, hc.HERE)
        hub.send("done", self.summary)
        print("playback finished:", json.dumps(self.summary), flush=True)


class App:
    def __init__(self, args):
        self.args = args
        self.hub = Hub()
        self.track = hc.load_track()
        self.player = None
        self.lock = threading.Lock()
        self.selected = os.path.abspath(args.file) if args.file else None
        self.acks = []

    def files(self):
        out = []
        for folder in ("Data for HID opperation", os.path.join("solution", "hmi", "standins")):
            for p in sorted(glob.glob(os.path.join(hc.ROOT, folder, "*.csv"))):
                out.append(p)
        if self.selected and self.selected not in out:
            out.insert(0, self.selected)
        return out

    def start(self, path):
        with self.lock:
            if self.player and self.player.is_alive():
                self.player.stop_flag.set(); self.player.join(timeout=2.0)
            self.selected = path
            self.player = Player(self.hub, path, self.args, self.track)
            self.player.start()

    def stop(self):
        with self.lock:
            if self.player and self.player.is_alive():
                self.player.stop_flag.set()


def make_handler(app):
    class H(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *a):
            pass

        def setup(self):
            super().setup()
            try:
                self.connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            except OSError:
                pass

        def _json(self, obj, code=200):
            body = json.dumps(obj).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store"); self.end_headers(); self.wfile.write(body)

        def do_GET(self):
            u = urlparse(self.path); q = parse_qs(u.query)
            if u.path in ("/", "/index.html"):
                with open(os.path.join(hc.HERE, "index.html"), "rb") as f:
                    body = f.read()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8"); self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store"); self.end_headers(); self.wfile.write(body)
            elif u.path == "/api/files":
                fl = app.files()
                self._json({"files": [{"id": k, "name": os.path.basename(p)} for k, p in enumerate(fl)],
                            "selected": fl.index(app.selected) if app.selected in fl else 0,
                            "playing": bool(app.player and app.player.is_alive())})
            elif u.path == "/api/track":
                self._json({"track_len": len(app.track), "total_laps": app.args.total_laps,
                            "tight": runs([r["corner_radius_m"] < 40.0 for r in app.track]),
                            "zones": runs([r["braking_zone"] > 0 for r in app.track])})
            elif u.path == "/api/start":
                fl = app.files()
                try:
                    path = fl[int(q.get("id", ["0"])[0])]
                except (ValueError, IndexError):
                    return self._json({"ok": False, "error": "unknown file"}, 400)
                app.start(path); self._json({"ok": True, "file": os.path.basename(path)})
            elif u.path == "/api/stop":
                app.stop(); self._json({"ok": True})
            elif u.path == "/api/ack":      # the screen reports what it actually received
                rec = {k: v[0] for k, v in q.items()}
                app.acks.append(rec); print("screen report:", json.dumps(rec), flush=True)
                self._json({"ok": True})
            elif u.path == "/api/summary":
                self._json({"summary": app.player.summary if app.player else None, "screens": app.acks[-4:]})
            elif u.path == "/events":
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream"); self.send_header("Cache-Control", "no-store")
                self.send_header("Connection", "keep-alive"); self.send_header("X-Accel-Buffering", "no"); self.end_headers()
                qu = app.hub.add()
                try:
                    self.wfile.write(b": connected\n\n"); self.wfile.flush()
                    while True:
                        try:
                            msg = qu.get(timeout=10.0)
                        except queue.Empty:
                            msg = ": keep-alive\n\n"
                        self.wfile.write(msg.encode()); self.wfile.flush()
                except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
                    pass
                finally:
                    app.hub.remove(qu)
            else:
                self.send_error(404)
    return H


def main():
    ap = argparse.ArgumentParser(description="Driver display for the lift-and-coast strategy")
    ap.add_argument("file", nargs="?", help="telemetry CSV to play (default: choose on the screen)")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--total-laps", type=int, default=22)
    ap.add_argument("--speed", type=float, default=1.0)
    ap.add_argument("--strategy", default=hc.STRATEGY)
    ap.add_argument("--autostart", action="store_true")
    args = ap.parse_args()
    if args.file and not os.path.exists(args.file):
        sys.exit("file not found: " + args.file)
    app = App(args)
    srv = ThreadingHTTPServer((args.host, args.port), make_handler(app))
    srv.daemon_threads = True
    print("driver display on http://%s:%d  (strategy: %s)" % ("localhost" if args.host in ("127.0.0.1", "0.0.0.0") else args.host,
                                                             args.port, os.path.relpath(args.strategy, hc.ROOT)), flush=True)
    if args.autostart and args.file:
        threading.Timer(3.0, lambda: app.start(os.path.abspath(args.file))).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
