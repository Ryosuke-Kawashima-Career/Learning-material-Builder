"""Slide preview: export a .pptx to one PNG per slide with Microsoft PowerPoint (Windows).

    uv run preview.py outputs/intro-to-rag/final/deck.pptx

Images go to <deck folder>/preview/ and are reused while the deck is unchanged.
LibreOffice is not installed here, so PowerPoint (through COM) is the renderer.
"""

import sys
from pathlib import Path

WIDTH = 1280   # px; height follows the slide's aspect ratio


def export_pngs(deck):
    """Return the slide images for deck, in order. Raises if PowerPoint can't be used."""
    deck = Path(deck).resolve()
    folder = deck.parent / "preview"
    stamp = folder / "stamp.txt"
    key = f"{deck.stat().st_mtime_ns} {deck.stat().st_size}"
    if stamp.exists() and stamp.read_text() == key:
        return sorted(folder.glob("slide-*.png"))

    import pythoncom
    import win32com.client

    folder.mkdir(exist_ok=True)
    for old in folder.glob("slide-*.png"):
        old.unlink()
    pythoncom.CoInitialize()   # needed in every thread that uses COM (Streamlit runs in one)
    try:
        app = win32com.client.Dispatch("PowerPoint.Application")
        pres = app.Presentations.Open(str(deck), ReadOnly=True, Untitled=False, WithWindow=False)
        try:
            setup = pres.PageSetup
            height = round(WIDTH * setup.SlideHeight / setup.SlideWidth)
            for i, slide in enumerate(pres.Slides, 1):
                slide.Export(str(folder / f"slide-{i:02d}.png"), "PNG", WIDTH, height)
        finally:
            pres.Close()
            if app.Presentations.Count == 0:   # don't close PowerPoint if the user has decks open
                app.Quit()
    finally:
        pythoncom.CoUninitialize()
    stamp.write_text(key)
    return sorted(folder.glob("slide-*.png"))


if __name__ == "__main__":
    for p in export_pngs(sys.argv[1]):
        print(p)
