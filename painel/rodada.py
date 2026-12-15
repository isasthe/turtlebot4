"""A rodada como processo filho do painel: missao/rodada.sh --aguardar, uma por vez.

O rodada.sh já dá a pose inicial (preparar.sh), confere LLM e visão, sobe os vigias e deixa o
coordenador esperando o pedido em /missao/comando. O painel só a inicia, acompanha e reinicia
("Nova rodada"); a saída vai para logs/painel-rodada-<data>.log.
"""
import os
import signal
import subprocess
import threading
import time
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


class Rodada:
    def __init__(self, config, robos, opcoes=(), ao_mudar=None):
        opcoes = list(opcoes)
        # PA8: a visão sai das opções fixas; cada iniciar() pode trocá-la (seletor do painel).
        # Sem --visao vale o padrão do missao/rodada.sh (ISAC_VISAO, senão robo); com --sem-visao não há escolha.
        self.visao = os.environ.get('ISAC_VISAO', 'robo')
        if '--visao' in opcoes:
            i = opcoes.index('--visao')
            self.visao = opcoes[i + 1]
            del opcoes[i:i + 2]
        if '--sem-visao' in opcoes:
            self.visao = None
        self.robos = list(robos)
        self.comando = ['bash', 'missao/rodada.sh', '--aguardar', '--config', config, '--robos', ' '.join(robos),
                        *opcoes]
        self.ao_mudar = ao_mudar or (lambda **_: None)
        self.processo = None
        self.saida = None
        self.trava = threading.Lock()

    def rodando(self):
        return self.processo is not None and self.processo.poll() is None

    def iniciar(self, visao=None):
        with self.trava:
            if self.rodando():
                return {'ok': False, 'erro': 'Já há uma rodada no ar.'}
            if visao in ('pc', 'robo') and self.visao:
                self.visao = visao
            comando = [*self.comando, '--visao', self.visao] if self.visao else self.comando
            (RAIZ / 'logs').mkdir(exist_ok=True)
            self.saida = RAIZ / 'logs' / f'painel-rodada-{datetime.now():%Y%m%d-%H%M%S}.log'
            with self.saida.open('w') as arquivo:
                # Sessão própria: o Ctrl+C do painel não chega à rodada; fechar() a encerra de propósito.
                self.processo = subprocess.Popen(comando, cwd=RAIZ, stdout=arquivo, stderr=subprocess.STDOUT,
                                                 stdin=subprocess.DEVNULL, start_new_session=True)
            self.ao_mudar(rodada='subindo', visao=self.visao, rodada_texto=f'Subindo a rodada (pose inicial, vigias, coordenador)… '
                                                         f'saída em logs/{self.saida.name}')
            threading.Thread(target=self._esperar, args=(self.processo,), daemon=True).start()
            return {'ok': True}

    def _esperar(self, processo):
        codigo = processo.wait()
        ultimas = [l for l in self.saida.read_text(errors='replace').splitlines() if l.strip()][-3:]
        if codigo == 0:
            self.ao_mudar(rodada='terminada', rodada_texto='Rodada encerrada. "Nova rodada" deixa outra esperando o pedido.')
        else:
            self.ao_mudar(rodada='falhou', rodada_texto=f'A rodada parou (código {codigo}): ' + ' | '.join(ultimas))

    def fechar(self):
        """Encerra a rodada como o Ctrl+C do terminal: metas canceladas, robôs param onde estão."""
        if self.rodando():
            os.killpg(self.processo.pid, signal.SIGINT)
            for _ in range(100):
                if not self.rodando():
                    return
                time.sleep(0.1)
            os.killpg(self.processo.pid, signal.SIGTERM)
