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
        self.w, self.h, self.dados = w, h, bytes(dados)
        self.x, self.y = x, y          # posição do canto na tela
        self._canais = None

    def canais(self):
        """Os canais (R, G, B) separados, 1 byte por pixel (calculado uma vez por foto)."""
        if self._canais is None:
            d = self.dados
            self._canais = (d[2::4], d[1::4], d[0::4])
        return self._canais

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


_TABELAS = {}


def _tabela(valor, tolerancia):
    """Tabela de 256 bytes: 1 onde o tom do canal está perto de `valor`, 0 no resto."""
    chave = (valor, tolerancia)
    t = _TABELAS.get(chave)
    if t is None:
        t = _TABELAS[chave] = bytes(1 if abs(v - valor) <= tolerancia else 0 for v in range(256))
    return t


def mascara(img, cor, tolerancia=40):
    """Máscara da cor: bytes com 1 por pixel (1 = tem a cor). None se não achou nenhum.

    É tudo feito por funções do próprio Python escritas em C (translate e contas com
    inteiros grandes), então olha TODOS os pixels e ainda é dezenas de vezes mais rápido
    que percorrer pixel a pixel."""
    if img.w == 0 or img.h == 0:
        return None
    n = img.w * img.h
    canal_r, canal_g, canal_b = img.canais()
    m = int.from_bytes(canal_g.translate(_tabela(cor[1], tolerancia)), "little")
    if m:
        m &= int.from_bytes(canal_r.translate(_tabela(cor[0], tolerancia)), "little")
    if m:
        m &= int.from_bytes(canal_b.translate(_tabela(cor[2], tolerancia)), "little")
    if not m:
        return None
    return m.to_bytes(n, "little")


def analisar_cor(img, cor, tolerancia=40, max_amostras=None):
    """Procura a cor na imagem.

    Devolve (fração, x_médio): fração = quanto da imagem tem essa cor (0 a 1);
    x_médio = posição horizontal média dos pixels dessa cor (na tela), ou None se não achou.
    """
    r = procurar(img, cor, tolerancia)
    if not r["n"]:
        return 0.0, None
    return r["n"] / (img.w * img.h), r["x"]


def procurar(img, cor, tolerancia=40, passo=1, bloco=0):
    """Procura a cor em todos os pixels da imagem (`passo` ficou só por compatibilidade).

    Devolve um dicionário com (tudo em coordenadas da tela):
      n        quantos pixels da cor
      x, y     centro dos pixels encontrados (None se não achou)
      dens     com bloco > 0: o quanto o quadradinho (bloco x bloco) mais cheio
               dessa cor está preenchido (0 a 1). Serve para achar ícones redondos,
               como o "!" da pesca, sem confundir com brilhos espalhados.
      bx, by   centro desse quadradinho
    """
    vazio = {"n": 0, "x": None, "y": None, "dens": 0.0, "bx": None, "by": None}
    m = mascara(img, cor, tolerancia)
    if m is None:
        return vazio
    w, h, um = img.w, img.h, b"\x01"

    # linhas: quantos pixels em cada uma (só as que têm algum)
    linhas = [m[y * w:(y + 1) * w].count(um) for y in range(h)]
    ys = [y for y, c in enumerate(linhas) if c]
    y0, y1 = ys[0], ys[-1] + 1
    total = sum(linhas)
    soma_y = sum(y * linhas[y] for y in ys)

    # colunas: só no trecho de linhas que tem a cor
    faixa = m[y0 * w:y1 * w]
    colunas = [faixa[x::w].count(um) for x in range(w)]
    soma_x = sum(x * c for x, c in enumerate(colunas) if c)

    r = {"n": total, "x": img.x + soma_x / total, "y": img.y + soma_y / total,
         "dens": 0.0, "bx": None, "by": None}
    if bloco and bloco > 0:
        xs = [x for x, c in enumerate(colunas) if c]
        bx0, bx1 = xs[0] // bloco, xs[-1] // bloco
        melhor, melhor_k = 0, None
        for by in range(y0 // bloco, (y1 - 1) // bloco + 1):
            a, b = by * bloco, min(h, (by + 1) * bloco)
            if not any(linhas[a:b]):
                continue
            pedaco = m[a * w:b * w]
            for bx in range(bx0, bx1 + 1):
                xa = bx * bloco
                xb = min(w, xa + bloco)
                c = sum(pedaco[x::w].count(um) for x in range(xa, xb))
                if c > melhor:
                    melhor, melhor_k = c, (bx, by)
        if melhor_k:
            r["dens"] = melhor / (bloco * bloco)
            r["bx"] = img.x + melhor_k[0] * bloco + bloco / 2
            r["by"] = img.y + melhor_k[1] * bloco + bloco / 2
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
