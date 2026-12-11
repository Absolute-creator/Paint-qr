"""Generate, render and scan the same QR image used by the editor."""

import ipaddress
import re
from urllib.parse import urlsplit, urlunsplit

import pygame
import qrcode
import zxingcpp
from PIL import Image

BORDER = 4
INK = (24, 21, 37)
PAPER = (255, 255, 255)
STYLES = ("Квадраты", "Скруглённые", "Точки")
DOMAIN_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", re.ASCII)


def site_url(text):
    text = text.strip()
    if not text or any(char.isspace() or ord(char) < 32 or char == "\\" for char in text):
        raise ValueError("Введите домен или полный адрес сайта.")
    if "://" not in text:
        text = "https://" + text
    try:
        parts = urlsplit(text)
        if parts.scheme not in ("http", "https") or not parts.hostname or parts.username is not None:
            raise ValueError
        host = parts.hostname
        port = parts.port
        if ":" in host:
            host = f"[{ipaddress.IPv6Address(host)}]"
        else:
            host = host.encode("idna").decode("ascii").lower()
            labels = host.removesuffix(".").split(".")
            if len(host) > 254 or not all(DOMAIN_LABEL.fullmatch(label) for label in labels):
                raise ValueError
        netloc = host if port is None else f"{host}:{port}"
    except ValueError:
        raise ValueError("Укажите корректный адрес HTTP или HTTPS.") from None
    return urlunsplit((parts.scheme, netloc, parts.path, parts.query, parts.fragment))


def generate(url):
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_H, border=0)
    qr.add_data(url)
    try:
        qr.make(fit=True)
    except qrcode.exceptions.DataOverflowError:
        raise ValueError("Адрес слишком длинный для QR-кода.") from None
    return qr.get_matrix()


def in_finder(column, row, size):
    return (column < 7 and (row < 7 or row >= size - 7)) or (row < 7 and column >= size - 7)


def render(matrix, style, cell=12):
    size = len(matrix)
    side = (size + BORDER * 2) * cell
    surface = pygame.Surface((side, side))
    surface.fill(PAPER)
    for row, values in enumerate(matrix):
        for column, dark in enumerate(values):
            if not dark:
                continue
            rect = pygame.Rect((column + BORDER) * cell, (row + BORDER) * cell, cell, cell)
            if style == 0 or in_finder(column, row, size):
                pygame.draw.rect(surface, INK, rect)
            elif style == 1:
                pygame.draw.rect(surface, INK, rect, border_radius=max(1, cell // 4))
            else:
                pygame.draw.circle(surface, INK, rect.center, max(1, round(cell * 0.48)))
    return surface


def decode(surface):
    pixels = pygame.image.tobytes(surface, "RGB")
    image = Image.frombytes("RGB", surface.get_size(), pixels)
    result = zxingcpp.read_barcode(image, formats=zxingcpp.BarcodeFormat.QRCode)
    return result.text if result else None
