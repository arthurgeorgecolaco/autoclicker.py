# -*- coding: utf-8 -*-
"""
Visão: tira "fotos" da tela e procura cores nelas.

Não precisa instalar nada: no Windows usa as funções do próprio sistema (GDI).
Fora do Windows tenta usar o Pillow (só para testes).

Coordenadas são sempre em pixels reais da tela (o app liga o modo "DPI aware").
"""

import sys

if sys.platform == "win32":
    import ctypes
    from ctypes import wintypes

    _user32 = ctypes.WinDLL("user32", use_last_error=True)
    _gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)

    _user32.GetDC.restype = wintypes.HDC
    _user32.GetDC.argtypes = [wintypes.HWND]
    _user32.ReleaseDC.restype = ctypes.c_int
    _user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
    _user32.GetSystemMetrics.restype = ctypes.c_int
    _user32.GetSystemMetrics.argtypes = [ctypes.c_int]
    _user32.GetForegroundWindow.restype = wintypes.HWND
    _user32.GetForegroundWindow.argtypes = []
    _user32.GetWindowTextW.restype = ctypes.c_int
    _user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    _gdi32.CreateCompatibleDC.restype = wintypes.HDC
    _gdi32.CreateCompatibleDC.argtypes = [wintypes.HDC]
    _gdi32.CreateCompatibleBitmap.restype = wintypes.HBITMAP
    _gdi32.CreateCompatibleBitmap.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int]
    _gdi32.SelectObject.restype = wintypes.HGDIOBJ
    _gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
    _gdi32.BitBlt.restype = wintypes.BOOL
    _gdi32.BitBlt.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                              wintypes.HDC, ctypes.c_int, ctypes.c_int, wintypes.DWORD]
    _gdi32.GetDIBits.restype = ctypes.c_int
    _gdi32.GetDIBits.argtypes = [wintypes.HDC, wintypes.HBITMAP, wintypes.UINT, wintypes.UINT,
                                 ctypes.c_void_p, ctypes.c_void_p, wintypes.UINT]
    _gdi32.DeleteObject.restype = wintypes.BOOL
    _gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
    _gdi32.DeleteDC.restype = wintypes.BOOL
    _gdi32.DeleteDC.argtypes = [wintypes.HDC]

    class _BITMAPINFOHEADER(ctypes.Structure):
        _fields_ = [("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG),
                    ("biHeight", wintypes.LONG), ("biPlanes", wintypes.WORD),
                    ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
                    ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", wintypes.LONG),
                    ("biYPelsPerMeter", wintypes.LONG), ("biClrUsed", wintypes.DWORD),
                    ("biClrImportant", wintypes.DWORD)]


class Imagem:
    """Uma 'foto' da tela: largura, altura e os pixels em BGRA (4 bytes por pixel)."""

    def __init__(self, w, h, dados, x=0, y=0):
        self.w, self.h, self.dados = w, h, dados
        self.x, self.y = x, y          # posição do canto na tela

    def pixel(self, x, y):
        """Cor (r, g, b) do pixel x, y (coordenadas dentro da imagem)."""
        i = (y * self.w + x) * 4
        d = self.dados
        return d[i + 2], d[i + 1], d[i]

    def cor_media(self, x, y, raio=1):
        """Média das cores em volta de x, y (evita pegar um pixel 'diferente' por azar)."""
        soma, n = [0, 0, 0], 0
        for yy in range(max(0, y - raio), min(self.h, y + raio + 1)):
            for xx in range(max(0, x - raio), min(self.w, x + raio + 1)):
                for k, v in enumerate(self.pixel(xx, yy)):
                    soma[k] += v
                n += 1
        return tuple(round(s / n) for s in soma)

    def recorte(self, x1, y1, x2, y2):
        """Pedaço da imagem (coordenadas dentro da imagem, x2/y2 exclusivos)."""
        x1, y1 = max(0, x1), max(0, y1)
        x2, y2 = min(self.w, x2), min(self.h, y2)
        if x2 <= x1 or y2 <= y1:
            return Imagem(0, 0, b"", self.x + x1, self.y + y1)
        linhas = []
        for yy in range(y1, y2):
            i = (yy * self.w + x1) * 4
            linhas.append(self.dados[i:i + (x2 - x1) * 4])
        return Imagem(x2 - x1, y2 - y1, b"".join(linhas), self.x + x1, self.y + y1)


def tamanho_tela():
    """Largura e altura do monitor principal."""
    if sys.platform == "win32":
        return _user32.GetSystemMetrics(0), _user32.GetSystemMetrics(1)
    from PIL import ImageGrab  # só para testes fora do Windows
    return ImageGrab.grab().size


def capturar(x1, y1, x2, y2):
    """Foto do retângulo (x1, y1) até (x2, y2) da tela."""
    w, h = int(x2 - x1), int(y2 - y1)
    if w <= 0 or h <= 0:
        raise ValueError("área vazia")
    if sys.platform == "win32":
        return _capturar_windows(int(x1), int(y1), w, h)
    from PIL import ImageGrab  # só para testes fora do Windows
    img = ImageGrab.grab(bbox=(x1, y1, x2, y2)).convert("RGBA")
    r, g, b, a = img.split()
    from PIL import Image
    return Imagem(w, h, Image.merge("RGBA", (b, g, r, a)).tobytes(), x1, y1)


def capturar_tela():
    w, h = tamanho_tela()
    return capturar(0, 0, w, h)


def _capturar_windows(x, y, w, h):
    tela = _user32.GetDC(None)
    memoria = _gdi32.CreateCompatibleDC(tela)
    bitmap = _gdi32.CreateCompatibleBitmap(tela, w, h)
    antigo = _gdi32.SelectObject(memoria, bitmap)
    try:
        # SRCCOPY | CAPTUREBLT (inclui janelas com transparência)
        _gdi32.BitBlt(memoria, 0, 0, w, h, tela, x, y, 0x00CC0020 | 0x40000000)
        info = _BITMAPINFOHEADER()
        info.biSize = ctypes.sizeof(info)
        info.biWidth, info.biHeight = w, -h      # altura negativa = de cima para baixo
        info.biPlanes, info.biBitCount, info.biCompression = 1, 32, 0
        buffer = ctypes.create_string_buffer(w * h * 4)
        _gdi32.GetDIBits(memoria, bitmap, 0, h, buffer, ctypes.byref(info), 0)
        return Imagem(w, h, buffer.raw, x, y)
    finally:
        _gdi32.SelectObject(memoria, antigo)
        _gdi32.DeleteObject(bitmap)
        _gdi32.DeleteDC(memoria)
        _user32.ReleaseDC(None, tela)


def analisar_cor(img, cor, tolerancia=40, max_amostras=15000):
    """Procura a cor na imagem.

    Devolve (fração, x_médio): fração = quanto da imagem tem essa cor (0 a 1);
    x_médio = posição horizontal média dos pixels dessa cor (na tela), ou None se não achou.
    """
    if img.w == 0 or img.h == 0:
        return 0.0, None
    total = img.w * img.h
    passo = 1
    while total / (passo * passo) > max_amostras:
        passo += 1
    cr, cg, cb = cor
    d, w, t = img.dados, img.w, tolerancia
    achados = soma_x = amostras = 0
    for yy in range(0, img.h, passo):
        base = yy * w * 4
        for xx in range(0, w, passo):
            i = base + xx * 4
            amostras += 1
            if abs(d[i + 2] - cr) <= t and abs(d[i + 1] - cg) <= t and abs(d[i] - cb) <= t:
                achados += 1
                soma_x += xx
    if not achados:
        return 0.0, None
    return achados / amostras, img.x + soma_x / achados


def procurar(img, cor, tolerancia=40, passo=1, bloco=0):
    """Procura a cor olhando 1 a cada `passo` pixels (mais rápido em áreas grandes).

    Devolve um dicionário com (tudo em coordenadas da tela):
      n        quantos pixels da cor (estimado)
      x, y     centro dos pixels encontrados (None se não achou)
      dens     com bloco > 0: o quanto o quadradinho (bloco x bloco) mais cheio
               dessa cor está preenchido (0 a 1). Serve para achar ícones redondos,
               como o "!" da pesca, sem confundir com brilhos espalhados.
      bx, by   centro desse quadradinho
    """
    vazio = {"n": 0, "x": None, "y": None, "dens": 0.0, "bx": None, "by": None}
    if img.w == 0 or img.h == 0:
        return vazio
    cr, cg, cb = cor
    d, w, t = img.dados, img.w, tolerancia
    achados = soma_x = soma_y = 0
    caixas = {}
    for yy in range(0, img.h, passo):
        base = yy * w * 4
        linha_caixa = (yy // bloco) * 100000 if bloco else 0
        for xx in range(0, w, passo):
            i = base + xx * 4
            if abs(d[i + 1] - cg) <= t and abs(d[i + 2] - cr) <= t and abs(d[i] - cb) <= t:
                achados += 1
                soma_x += xx
                soma_y += yy
                if bloco:
                    k = linha_caixa + xx // bloco
                    caixas[k] = caixas.get(k, 0) + 1
    if not achados:
        return vazio
    r = {"n": achados * passo * passo, "x": img.x + soma_x / achados,
         "y": img.y + soma_y / achados, "dens": 0.0, "bx": None, "by": None}
    if caixas:
        k, c = max(caixas.items(), key=lambda kv: kv[1])
        por_caixa = (-(-bloco // passo)) ** 2
        r["dens"] = c / por_caixa
        r["bx"] = img.x + (k % 100000) * bloco + bloco / 2
        r["by"] = img.y + (k // 100000) * bloco + bloco / 2
    return r


def contar_cor(img, cor, tolerancia=40):
    """Quantos pixels da imagem têm essa cor (estimado quando a imagem é grande)."""
    fracao, _ = analisar_cor(img, cor, tolerancia)
    return round(fracao * img.w * img.h)


def para_ppm(img):
    """Converte para o formato PPM (que o Tkinter mostra sem precisar do Pillow)."""
    rgb = bytearray(img.w * img.h * 3)
    dados = img.dados
    rgb[0::3] = dados[2::4]
    rgb[1::3] = dados[1::4]
    rgb[2::3] = dados[0::4]
    return f"P6 {img.w} {img.h} 255 ".encode() + bytes(rgb)


def janela_ativa():
    """Título da janela que está em primeiro plano (ex.: 'Roblox')."""
    if sys.platform != "win32":
        return ""
    hwnd = _user32.GetForegroundWindow()
    if not hwnd:
        return ""
    buffer = ctypes.create_unicode_buffer(256)
    _user32.GetWindowTextW(hwnd, buffer, 256)
    return buffer.value
