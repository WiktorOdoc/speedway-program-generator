import sys

from speedway.gui import App

if __name__ == "__main__":
    # Rider names need UTF-8, which Windows does not use for redirected output.
    if sys.stdout:
        sys.stdout.reconfigure(encoding="utf-8")
    App().mainloop()
