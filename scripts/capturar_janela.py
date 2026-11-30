"""Salva em PNG uma janela X11 pelo título, sem dependências além do numpy.

Uso, no container da simulação (mesmo DISPLAY do RViz e do Gazebo):
    python3 scripts/capturar_janela.py RViz logs/rviz.png
    python3 scripts/capturar_janela.py Gazebo logs/gazebo.png
"""

import ctypes
import ctypes.util
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from missao.mapa import salvar_png  # noqa: E402

x11 = ctypes.cdll.LoadLibrary(ctypes.util.find_library('X11'))
x11.XOpenDisplay.restype = ctypes.c_void_p
x11.XDefaultRootWindow.restype = ctypes.c_ulong
x11.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
x11.XQueryTree.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(ctypes.c_ulong),
                           ctypes.POINTER(ctypes.c_ulong), ctypes.POINTER(ctypes.POINTER(ctypes.c_ulong)),
                           ctypes.POINTER(ctypes.c_uint)]
x11.XFetchName.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(ctypes.c_char_p)]


class Atributos(ctypes.Structure):
    _fields_ = [('x', ctypes.c_int), ('y', ctypes.c_int), ('width', ctypes.c_int), ('height', ctypes.c_int),
                ('border_width', ctypes.c_int), ('depth', ctypes.c_int), ('visual', ctypes.c_void_p),
                ('root', ctypes.c_ulong), ('class', ctypes.c_int), ('bit_gravity', ctypes.c_int),
                ('win_gravity', ctypes.c_int), ('backing_store', ctypes.c_int),
                ('backing_planes', ctypes.c_ulong), ('backing_pixel', ctypes.c_ulong),
                ('save_under', ctypes.c_int), ('colormap', ctypes.c_ulong),
                ('map_installed', ctypes.c_int), ('map_state', ctypes.c_int),
                ('all_event_masks', ctypes.c_long), ('your_event_mask', ctypes.c_long),
                ('do_not_propagate_mask', ctypes.c_long), ('override_redirect', ctypes.c_int),
                ('screen', ctypes.c_void_p)]


class Imagem(ctypes.Structure):
    _fields_ = [('width', ctypes.c_int), ('height', ctypes.c_int), ('xoffset', ctypes.c_int),
                ('format', ctypes.c_int), ('data', ctypes.POINTER(ctypes.c_ubyte)),
                ('byte_order', ctypes.c_int), ('bitmap_unit', ctypes.c_int),
                ('bitmap_bit_order', ctypes.c_int), ('bitmap_pad', ctypes.c_int),
                ('depth', ctypes.c_int), ('bytes_per_line', ctypes.c_int),
                ('bits_per_pixel', ctypes.c_int)]


x11.XGetWindowAttributes.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(Atributos)]
x11.XGetImage.restype = ctypes.POINTER(Imagem)
x11.XGetImage.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int, ctypes.c_int, ctypes.c_uint,
                          ctypes.c_uint, ctypes.c_ulong, ctypes.c_int]


def janelas(tela, janela):
    raiz, pai = ctypes.c_ulong(), ctypes.c_ulong()
    filhos, n = ctypes.POINTER(ctypes.c_ulong)(), ctypes.c_uint()
    if not x11.XQueryTree(tela, janela, ctypes.byref(raiz), ctypes.byref(pai), ctypes.byref(filhos), ctypes.byref(n)):
        return
    for i in range(n.value):
        filho = filhos[i]
        nome = ctypes.c_char_p()
        if x11.XFetchName(tela, filho, ctypes.byref(nome)) and nome.value:
            yield filho, nome.value.decode(errors='replace')
        yield from janelas(tela, filho)


def main():
    titulo, saida = sys.argv[1], sys.argv[2]
    tela = x11.XOpenDisplay(None)
    if not tela:
        raise SystemExit('Sem DISPLAY X11.')
    candidatas = []
    for janela, nome in janelas(tela, x11.XDefaultRootWindow(tela)):
        attr = Atributos()
        x11.XGetWindowAttributes(tela, janela, ctypes.byref(attr))
        if titulo.casefold() in nome.casefold() and attr.map_state == 2:
            candidatas.append((attr.width * attr.height, janela, nome, attr.width, attr.height))
    if not candidatas:
        raise SystemExit(f'Nenhuma janela visível com "{titulo}" no título.')
    _, janela, nome, largura, altura = max(candidatas)
    img = x11.XGetImage(tela, janela, 0, 0, largura, altura, 0xFFFFFFFF, 2).contents
    bruto = np.ctypeslib.as_array(img.data, shape=(img.height * img.bytes_per_line,))
    pixels = bruto.reshape(img.height, img.bytes_per_line)[:, :img.width * 4].reshape(img.height, img.width, 4)
    salvar_png(saida, pixels[:, :, [2, 1, 0]].copy())
    print(f'{nome} ({largura}x{altura}) -> {saida}')


if __name__ == '__main__':
    main()
