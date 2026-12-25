"""Run as a separate process: render an HTML mockup to PNG. JavaScript and remote content are off.

python3 ui_shot.py page.html out.png width height
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
# the outer bwrap sandbox isolates the process; Chromium's own sandbox cannot nest inside it
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--no-sandbox --disable-gpu")


def main() -> int:
    from PyQt6.QtCore import QTimer, QUrl
    from PyQt6.QtWebEngineCore import QWebEngineSettings
    from PyQt6.QtWebEngineWidgets import QWebEngineView
    from PyQt6.QtWidgets import QApplication

    page, png, width, height = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
    app = QApplication(sys.argv[:1])
    view = QWebEngineView()
    s = view.settings()
    s.setAttribute(QWebEngineSettings.WebAttribute.JavascriptEnabled, False)
    s.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, False)
    s.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessFileUrls, False)
    view.resize(width, height)
    result = {"code": 1}

    def grab():
        if view.grab().save(png):
            result["code"] = 0
            print("GRAFIT_OK %dx%d" % (width, height))
        app.quit()

    view.loadFinished.connect(lambda ok: QTimer.singleShot(800, grab) if ok else app.quit())
    view.load(QUrl.fromLocalFile(os.path.abspath(page)))
    view.show()
    QTimer.singleShot(30000, app.quit)
    app.exec()
    return result["code"]


if __name__ == "__main__":
    sys.exit(main())
