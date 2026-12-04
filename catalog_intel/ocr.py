"""Tesseract discovery and unmodified-image OCR with word coordinates."""
import os
from pathlib import Path
import shutil


def configure():
    import pytesseract
    candidates = [os.environ.get("TESSERACT_CMD"), shutil.which("tesseract"),
                  r"C:\Program Files\Tesseract-OCR\tesseract.exe"]
    # Windows installers may use a custom location; discover their uninstall entry.
    if os.name == "nt":
        import winreg
        for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
            for base in (r"Software\Microsoft\Windows\CurrentVersion\Uninstall",
                         r"Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"):
                try:
                    with winreg.OpenKey(hive, base) as key:
                        for i in range(winreg.QueryInfoKey(key)[0]):
                            name = winreg.EnumKey(key, i)
                            if "tesseract" in name.lower():
                                with winreg.OpenKey(key, name) as entry:
                                    uninstall = winreg.QueryValueEx(entry, "UninstallString")[0].strip('"')
                                    candidates.append(str(Path(uninstall).parent / "tesseract.exe"))
                except OSError:
                    continue
    command = next((p for p in candidates if p and Path(p).is_file()), None)
    if not command:
        raise RuntimeError("Install Tesseract or set TESSERACT_CMD to its executable")
    pytesseract.pytesseract.tesseract_cmd = command
    return str(pytesseract.get_tesseract_version())


def words(image, psm=6):
    import pytesseract
    configure()
    data = pytesseract.image_to_data(image, config=f"--psm {int(psm)}", output_type=pytesseract.Output.DICT)
    result = []
    for i, value in enumerate(data["text"]):
        if value.strip():
            x, y, w, h = (data[k][i] for k in ("left", "top", "width", "height"))
            result.append(dict(text=value, bbox=[x, y, x+w, y+h], confidence=float(data["conf"][i]),
                               line=[data[k][i] for k in ("block_num", "par_num", "line_num")]))
    return result


def preprocess(image, mode):
    from PIL import Image, ImageFilter, ImageOps
    gray = image.convert("L")
    if mode == "contrast":
        return ImageOps.autocontrast(gray)
    if mode == "denoise":
        return gray.filter(ImageFilter.MedianFilter(3))
    if mode == "deskew":
        import cv2
        import numpy as np
        array = np.array(gray)
        # Search only small angles; maximize horizontal ink projection concentration.
        best, score = array, -1
        for angle in sorted(np.linspace(-3, 3, 25), key=abs):
            matrix = cv2.getRotationMatrix2D((array.shape[1]/2,array.shape[0]/2),float(angle),1)
            rotated = cv2.warpAffine(array,matrix,(array.shape[1],array.shape[0]),borderValue=255)
            _, ink = cv2.threshold(rotated, 0, 1, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
            candidate = float(np.var(ink.sum(axis=1)))
            if candidate > score:
                best, score = rotated, candidate
        return Image.fromarray(best)
    if mode == "raw":
        return image
    raise ValueError(f"Unknown preprocessing mode: {mode}")


if __name__ == "__main__":
    print(f"Tesseract {configure()}")
