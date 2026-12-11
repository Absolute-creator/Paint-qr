"""A Pygame workspace for drawing and reading website QR codes."""

from datetime import datetime
from pathlib import Path

import pygame

from qr_code import BORDER, STYLES, decode, generate, render, site_url

SIZE = (1040, 700)
BACKGROUND = "#111019"
PANEL = "#1c1a28"
BORDER_COLOR = "#393549"
TEXT = "#f4f0ff"
MUTED = "#b5aec7"
ACCENT = "#c8adff"
INK = "#201334"
GREEN = "#9ce3bb"
WARNING = "#ffb8a7"

ADDRESS = pygame.Rect(50, 180, 328, 48)
CANVAS = pygame.Rect(476, 170, 492, 432)
FULL_LINK = pygame.Rect(864, 655, 144, 34)
CLOSE_LINK = pygame.Rect(884, 76, 80, 34)
STYLE_BUTTONS = [pygame.Rect(x, 281, w, 38) for x, w in [(50, 100), (156, 118), (280, 98)]]
BUTTONS = {
    "generate": pygame.Rect(50, 343, 328, 46),
    "undo": pygame.Rect(50, 459, 157, 36),
    "reset": pygame.Rect(215, 459, 163, 36),
    "scan": pygame.Rect(50, 521, 328, 44),
    "save": pygame.Rect(50, 575, 328, 38),
}


def paint_line(matrix, start, end, dark):
    """Fill all cells between consecutive pointer events."""
    x, y = start
    dx, dy = end[0] - x, end[1] - y
    steps = max(abs(dx), abs(dy), 1)
    for step in range(steps + 1):
        col = x + round(dx * step / steps)
        row = y + round(dy * step / steps)
        matrix[row][col] = dark


class Editor:
    def __init__(self):
        self.screen = pygame.display.set_mode(SIZE)
        pygame.display.set_caption("Paint QR")
        self.fonts = {
            size: pygame.font.SysFont("dejavusans,arial", size, bold)
            for size, bold in [(14, False), (16, False), (18, True), (24, True), (40, True)]
        }
        self.address = "example.com"
        self.focus = False
        self.replace_address = False
        self.style = 0
        self.stroke = None
        self.last_cell = None
        self.history = []
        self.generated_url = ""
        self.message = ""
        self.result = ""
        self.show_link = False
        self.message_color = MUTED
        self.create_qr()

    def status(self, message="", result="", color=MUTED):
        self.message, self.result, self.message_color = message, result, color

    def refresh(self):
        side = len(self.matrix) + BORDER * 2
        self.cell = CANVAS.height // side
        self.image = render(self.matrix, self.style)
        self.preview = render(self.matrix, self.style, self.cell)
        self.image_rect = self.preview.get_rect(center=CANVAS.center)

    def create_qr(self):
        try:
            url = site_url(self.address)
            matrix = generate(url)
        except ValueError as error:
            self.status(str(error), color=WARNING)
            return
        self.generated_url = url
        self.original = matrix
        self.matrix = [row.copy() for row in matrix]
        self.history.clear()
        self.status("Нажмите «Считать ссылку» для проверки.")
        self.refresh()

    def set_style(self, style):
        if self.style != style:
            self.style = style
            self.status("Стиль изменён. Проверьте ссылку.")
            self.refresh()

    def remember(self):
        self.history.append([row.copy() for row in self.matrix])
        if len(self.history) > 60:
            self.history.pop(0)

    def undo(self):
        if self.history:
            self.matrix = self.history.pop()
            self.status("Действие отменено. Проверьте ссылку.")
            self.refresh()

    def reset(self):
        if self.matrix != self.original:
            self.remember()
            self.matrix = [row.copy() for row in self.original]
            self.status("Восстановлен исходный рисунок.")
            self.refresh()

    def scan(self):
        result = decode(self.image)
        if result is None:
            self.status("Код не читается. Отмените часть правок.", color=WARNING)
        elif result != self.generated_url:
            self.status("Считанный адрес отличается от заданного", result, WARNING)
        else:
            self.status("Считанная ссылка", result, GREEN)

    def save(self):
        directory = Path.cwd() / "qr-exports"
        filename = f"paint-qr-{datetime.now():%Y%m%d-%H%M%S-%f}.png"
        try:
            directory.mkdir(exist_ok=True)
            pygame.image.save(self.image, str(directory / filename))
        except (OSError, pygame.error):
            self.status("Не удалось сохранить PNG.", color=WARNING)
        else:
            self.status(f"Сохранено в qr-exports/{filename}", self.result, GREEN)

    def cell_at(self, position):
        x = (position[0] - self.image_rect.x) // self.cell - BORDER
        y = (position[1] - self.image_rect.y) // self.cell - BORDER
        if 0 <= x < len(self.matrix) and 0 <= y < len(self.matrix):
            return x, y
        return None

    def draw_at(self, cell):
        if cell is not None and cell != self.last_cell:
            paint_line(self.matrix, self.last_cell or cell, cell, self.stroke == 1)
            self.status("Рисунок изменён. Проверьте ссылку.")
            self.refresh()
        self.last_cell = cell

    def focus_address(self, active):
        self.focus = active
        self.replace_address = False
        if active:
            pygame.key.start_text_input()
        else:
            pygame.key.stop_text_input()

    def handle(self, event):
        if self.show_link:
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                self.show_link = False
            elif event.type == pygame.MOUSEBUTTONDOWN and CLOSE_LINK.collidepoint(event.pos):
                self.show_link = False
            return
        if event.type == pygame.WINDOWFOCUSLOST:
            self.stroke = self.last_cell = None
        elif event.type == pygame.TEXTINPUT and self.focus:
            base = "" if self.replace_address else self.address
            self.address = (base + event.text)[:4096]
            self.replace_address = False
        elif event.type == pygame.KEYDOWN:
            if self.focus:
                if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                    self.focus_address(False)
                    self.create_qr()
                elif event.key == pygame.K_ESCAPE:
                    self.focus_address(False)
                elif event.key == pygame.K_BACKSPACE:
                    self.address = "" if self.replace_address else self.address[:-1]
                    self.replace_address = False
                elif event.key == pygame.K_a and event.mod & (pygame.KMOD_CTRL | pygame.KMOD_META):
                    self.replace_address = True
            elif event.key == pygame.K_z and event.mod & (pygame.KMOD_CTRL | pygame.KMOD_META):
                self.undo()
        elif event.type == pygame.MOUSEBUTTONDOWN:
            if event.button == 1:
                self.focus_address(ADDRESS.collidepoint(event.pos))
                if self.result and FULL_LINK.collidepoint(event.pos):
                    self.show_link = True
                    return
                for style, bounds in enumerate(STYLE_BUTTONS):
                    if bounds.collidepoint(event.pos):
                        self.set_style(style)
                        return
                for action, bounds in BUTTONS.items():
                    if bounds.collidepoint(event.pos):
                        getattr(self, "create_qr" if action == "generate" else action)()
                        return
            cell = self.cell_at(event.pos)
            if event.button in (1, 3) and cell is not None and self.stroke is None:
                self.remember()
                self.stroke = event.button
                self.draw_at(cell)
        elif event.type == pygame.MOUSEMOTION and self.stroke is not None:
            self.draw_at(self.cell_at(event.pos))
        elif event.type == pygame.MOUSEBUTTONUP and event.button == self.stroke:
            self.draw_at(self.cell_at(event.pos))
            self.stroke = self.last_cell = None

    def label(self, value, position, size=16, color=TEXT):
        self.screen.blit(self.fonts[size].render(value, True, color), position)

    def box(self, bounds, fill, outline=None, radius=12):
        pygame.draw.rect(self.screen, fill, bounds, border_radius=radius)
        if outline:
            pygame.draw.rect(self.screen, outline, bounds, width=1, border_radius=radius)

    def button(self, bounds, title, selected=False, enabled=True):
        hover = enabled and bounds.collidepoint(pygame.mouse.get_pos())
        fill = ACCENT if selected else ("#322a44" if hover else PANEL)
        if selected and hover:
            fill = "#dac7ff"
        self.box(bounds, fill, None if selected else BORDER_COLOR, radius=9)
        color = INK if selected else (TEXT if enabled else MUTED)
        label = self.fonts[14].render(title, True, color)
        self.screen.blit(label, label.get_rect(center=bounds.center))

    def wrapped(self, value, x, y, width, max_lines, color, size=14):
        font = self.fonts[size]
        for line in range(max_lines):
            if not value:
                break
            length = min(len(value), width)
            marker = "…" if line == max_lines - 1 and length < len(value) else ""
            while font.size(value[:length] + marker)[0] > width:
                length -= 1
                if line == max_lines - 1:
                    marker = "…"
            self.label(value[:length] + marker, (x, y + line * 18), size, color)
            value = value[length:]

    def draw(self):
        self.screen.fill(BACKGROUND)
        self.label("Paint QR", (32, 24), 40)
        self.label("Создание и редактирование QR-кодов для сайтов", (34, 78), 16, MUTED)
        self.box((32, 124, 364, 520), PANEL, BORDER_COLOR, 20)
        self.box((416, 124, 592, 520), PANEL, BORDER_COLOR, 20)
        self.label("Адрес сайта", (50, 149), 16)
        self.box(ADDRESS, BACKGROUND, ACCENT if self.focus else BORDER_COLOR)
        address_surface = self.fonts[16].render(
            self.address or "example.com", True, TEXT if self.address else MUTED
        )
        clip = ADDRESS.inflate(-24, -4)
        self.screen.set_clip(clip)
        start = clip.left - max(0, address_surface.get_width() - clip.width + 2)
        if self.replace_address:
            pygame.draw.rect(self.screen, "#534069", (start, 190, address_surface.get_width(), 26))
        self.screen.blit(address_surface, (start, 193))
        if self.focus and not self.replace_address and pygame.time.get_ticks() % 1000 < 500:
            caret = min(start + address_surface.get_width() + 1, clip.right - 1)
            pygame.draw.line(self.screen, ACCENT, (caret, 192), (caret, 215))
        self.screen.set_clip(None)
        self.label("Форма модулей", (50, 252), 16)
        for style, bounds in enumerate(STYLE_BUTTONS):
            self.button(bounds, STYLES[style], selected=self.style == style)
        self.button(BUTTONS["generate"], "Создать QR-код", selected=True)
        self.label("Рисование", (50, 408), 16)
        self.label("ЛКМ рисует  ·  ПКМ стирает", (50, 431), 14, MUTED)
        self.button(BUTTONS["undo"], "Отменить", enabled=bool(self.history))
        self.button(BUTTONS["reset"], "Сбросить", enabled=self.matrix != self.original)
        self.button(BUTTONS["scan"], "Считать ссылку", selected=True)
        self.button(BUTTONS["save"], "Сохранить PNG")
        self.label("Полотно", (438, 143), 18)
        dims = f"{len(self.matrix)} × {len(self.matrix)}"
        self.label(dims, (978 - self.fonts[14].size(dims)[0], 147), 14, MUTED)
        self.screen.blit(self.preview, self.image_rect)
        if (cell := self.cell_at(pygame.mouse.get_pos())) is not None:
            x, y = cell
            px = self.image_rect.x + (x + BORDER) * self.cell
            py = self.image_rect.y + (y + BORDER) * self.cell
            pygame.draw.rect(self.screen, "#a26cff", (px, py, self.cell, self.cell), 1)
        self.label("ЛКМ / ПКМ по клеткам  ·  Ctrl+Z — отменить", (438, 615), 14, MUTED)
        if self.result:
            self.label(self.message, (34, 654), 14, self.message_color)
            self.wrapped(self.result, 34, 674, 814, 1, TEXT)
            self.button(FULL_LINK, "Вся ссылка")
        else:
            self.wrapped(self.message, 34, 663, 970, 1, self.message_color)
        if self.show_link:
            shade = pygame.Surface(SIZE, pygame.SRCALPHA)
            shade.fill((0, 0, 0, 165))
            self.screen.blit(shade, (0, 0))
            self.box((54, 60, 932, 580), PANEL, BORDER_COLOR, 20)
            self.label("Считанная ссылка", (78, 79), 24)
            self.button(CLOSE_LINK, "Закрыть")
            self.wrapped(self.result, 78, 132, 884, 27, TEXT)

    def run(self):
        clock = pygame.time.Clock()
        pygame.key.stop_text_input()
        pygame.key.set_repeat(350, 45)
        while True:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return
                self.handle(event)
            self.draw()
            pygame.display.flip()
            clock.tick(60)


def main():
    pygame.display.init()
    pygame.font.init()
    try:
        Editor().run()
    finally:
        pygame.quit()


if __name__ == "__main__":
    main()
