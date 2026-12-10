import tkinter as tk
from tkinter import messagebox

if __name__ == "__main__":
    try:
        from speedway.gui import App

        app = App()
    except Exception as error:
        # There is no console to show it in, e.g. when a package is missing.
        tk.Tk().withdraw()
        messagebox.showerror("Speedway Program Generator", f"{type(error).__name__}: {error}")
        raise SystemExit(1)
    app.mainloop()
