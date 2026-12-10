"""Último quadro JPEG e últimas caixas de cada robô, entre a ponte ROS e o servidor web.

Não depende de ROS: a ponte entrega bytes JPEG e listas de caixas; o servidor espera o próximo quadro.
"""
import threading
import time


class Cameras:
    def __init__(self, robos):
        self.robos = list(robos)
        self.cond = threading.Condition()
        self.jpeg = {}      # robo -> bytes do último quadro
        self.numero = {}    # robo -> quantos quadros chegaram
        self.quando = {}    # robo -> time.time() do último quadro
        self.caixas = {}    # robo -> (time.time(), lista do /robotN/visao/deteccoes)
        self._janela = {r: [] for r in self.robos}   # instantes recentes, para os quadros por segundo

    def quadro(self, robo, dados):
        agora = time.time()
        with self.cond:
            self.jpeg[robo] = bytes(dados)
            self.numero[robo] = self.numero.get(robo, 0) + 1
            self.quando[robo] = agora
            janela = self._janela.setdefault(robo, [])
            janela.append(agora)
            while janela and agora - janela[0] > 5:
                janela.pop(0)
            self.cond.notify_all()

    def deteccoes(self, robo, lista):
        self.caixas[robo] = (time.time(), lista)

    def esperar(self, robo, visto, tempo=5.0):
        """Espera um quadro mais novo que `visto` e devolve (numero, jpeg); jpeg None se não veio."""
        with self.cond:
            self.cond.wait_for(lambda: self.numero.get(robo, 0) != visto, tempo)
            n = self.numero.get(robo, 0)
            return n, (self.jpeg.get(robo) if n != visto else None)

    def resumo(self):
        """O que a página precisa para desenhar as caixas e avisar câmera parada."""
        agora = time.time()
        saida = {}
        for r in self.robos:
            quando = self.quando.get(r)
            janela = [t for t in self._janela.get(r, []) if agora - t <= 5]
            t_caixas, lista = self.caixas.get(r, (None, []))
            saida[r] = {
                'idade': None if quando is None else round(agora - quando, 1),
                'fps': round(len(janela) / 5, 1),
                # Como no ver_deteccoes.py: caixas com mais de 1 s não valem para o quadro atual.
                'caixas': lista if t_caixas is not None and agora - t_caixas < 1.0 else [],
            }
        return saida
