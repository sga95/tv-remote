# Temporary: why is the page not drawn on Android 10? Taken away before the merge.
import http.server, os, sys, threading, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import phone_test as P
r, phone, out = P.Remote(), P.Phone(), sys.argv[1]
os.makedirs(out, exist_ok=True)
r.link()


class Both(http.server.BaseHTTPRequestHandler):
    def do_GET(me):
        code, head, text = (200, {}, P.PLAIN) if me.path == "/plain" else r.browser(me.path)
        me.send_response(code)
        me.send_header("Content-Type", head.get("Content-Type") or "text/html")
        me.end_headers()
        me.wfile.write(text.encode())

    def log_message(me, *_):
        pass


s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Both)
threading.Thread(target=s.serve_forever, daemon=True).start()
print(phone.shell("getprop ro.build.type; getprop ro.hardware.egl; dumpsys SurfaceFlinger | grep -m3 -i gles; pm list packages | grep -i -e webview -e browser"))
for n, flags in enumerate(("", "--disable-gpu-rasterization", "--disable-gpu-rasterization --disable-oop-rasterization", "--disable-gpu", "--ignore-gpu-blacklist")):
    phone.shell("rm -f /data/local/tmp/webview-command-line" if not flags else "echo '_ %s' > /data/local/tmp/webview-command-line; chmod 644 /data/local/tmp/webview-command-line" % flags)
    for name, path in (("plain", "/plain"), ("page", "/" + r.ns["TOKEN"])):
        phone.shell("am force-stop " + P.SHELL)
        said = phone.shell("am start -a android.intent.action.VIEW -n %s/.WebViewBrowserActivity -d http://%s:%d%s" % (P.SHELL, P.PHONE_SEES, s.server_port, path))
        time.sleep(7)
        print("DIAG", n, repr(flags), name, phone.colours(), "colours", "ERROR" if "Error" in said else "", flush=True)
        open(os.path.join(out, "diag-%d-%s.png" % (n, name)), "wb").write(phone.adb("exec-out", "screencap", "-p"))
phone.shell("rm -f /data/local/tmp/webview-command-line; am force-stop " + P.SHELL)
r.close()
os._exit(0)
