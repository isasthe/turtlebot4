"""Configuração da missão: um YAML por ambiente (maze, laboratório)."""

import os
from dataclasses import dataclass, field
from pathlib import Path

import yaml


@dataclass
class Robo:
    nome: str
    doca: tuple            # (x, y, yaw em graus) no referencial map, com o robô acoplado
    aproximacao: float     # distância da pose de aproximação até a doca, em metros


@dataclass
class Config:
    origem: Path
    mapa: str
    pontos: str
    robos: list
    tempo: dict
    confirmacao: dict
    percepcao: dict
    geracao: dict
    catalogo: dict                       # id -> descrição em português
    simulacao: dict = field(default_factory=dict)
    estrategia: str = 'gulosa'
    lugares: dict = field(default_factory=dict)   # nome -> {'descricao', 'pose': (x, y, yaw)}
    acoplamento: dict = field(default_factory=dict)  # docas_vizinhas (m)
    corredor: dict = field(default_factory=dict)     # estratégia corredor: porta, y_max, robos
    areas_busca: list = field(default_factory=list)  # só estas áreas do arquivo de pontos; vazia = todas
    # Só em YAMLs de ensaio (ensaios de um robô, fora do desafio); vazio no desafio. Chaves:
    #   pontos_fora: {area: [n, ...]}  tira os pontos n (ordem do arquivo de pontos) da busca
    #   sem_confirmacao: true          robô sozinho: o objeto visto já conta como concluído
    #   repetir_pontos: false          desliga a nova volta (padrão: ligada; visitou todos e falta objeto, os pontos voltam)
    ensaio: dict = field(default_factory=dict)

    def _areas_lidas(self):
        areas = yaml.safe_load(Path(self.pontos).read_text())['areas']
        fora = set(self.areas_busca) - set(areas)
        if fora:
            raise ValueError(f'areas_busca com áreas que não existem em {Path(self.pontos).name}: {sorted(fora)}')
        areas = {nome: area for nome, area in areas.items() if not self.areas_busca or nome in self.areas_busca}
        return areas

    def areas(self):
        fora = (self.ensaio.get('pontos_fora') or {})
        areas = self._areas_lidas()
        if set(fora) - set(areas):
            raise ValueError(f'ensaio.pontos_fora com áreas fora da busca: {sorted(set(fora) - set(areas))}')
        return {nome: [tuple(p) for i, p in enumerate(area['pontos']) if i not in fora.get(nome, ())]
                for nome, area in areas.items()}

    def limites_setores(self):
        """Setores de `geracao.setores` como retângulos fechados [(nome, (x0, x1), (y0, y1))].

        Lado sem limite (null): 1 m além do ponto mais extremo do setor no arquivo de pontos
        (sem isso a área livre vazaria para o corredor). Usado pelo desenhar_setores.py e pelo painel.
        """
        pontos = yaml.safe_load(Path(self.pontos).read_text())['areas']
        saida = []
        for s in self.geracao.get('setores') or []:
            seus = [p[:2] for p in pontos.get(s['nome'], {}).get('pontos', [])] or [[0.0, 0.0]]
            xs, ys = [p[0] for p in seus], [p[1] for p in seus]
            (xa, xb), (ya, yb) = s.get('x') or [None, None], s.get('y') or [None, None]
            saida.append((s['nome'],
                          (xa if xa is not None else min(xs) - 1.0, xb if xb is not None else max(xs) + 1.0),
                          (ya if ya is not None else min(ys) - 1.0, yb if yb is not None else max(ys) + 1.0)))
        return saida

    def descricoes(self):
        """Nome da área -> descrição em português, para o orquestrador."""
        return {nome: area.get('descricao', nome) for nome, area in self._areas_lidas().items()}


def _resolver(base, caminho):
    caminho = Path(caminho)
    return str(caminho if caminho.is_absolute() else (base / caminho).resolve())


def carregar_lugares(caminho):
    """Lê o arquivo de lugares: `lugares: {nome: {descricao, pose: [x, y, yaw em graus], apelidos: [...]}}`."""
    dados = yaml.safe_load(Path(caminho).read_text()) or {}
    lugares = {}
    for nome, item in (dados.get('lugares') or {}).items():
        pose = item.get('pose') if isinstance(item, dict) else None
        if not isinstance(pose, (list, tuple)) or len(pose) != 3:
            raise ValueError(f'{Path(caminho).name}: o lugar {nome} precisa de pose [x, y, yaw]')
        lugares[str(nome)] = {'descricao': str(item.get('descricao', nome)),
                              'pose': tuple(float(v) for v in pose),
                              'apelidos': tuple(str(a) for a in item.get('apelidos') or ())}
    # Apelido repetido (LL10): a mesma palavra levaria a dois lugares; melhor não iniciar.
    from missao.ordem import normalizar
    donos = {}
    for nome, item in lugares.items():
        for apelido in (nome, nome.replace('_', ' '), *item['apelidos']):
            chave = normalizar(apelido)
            if donos.setdefault(chave, nome) != nome:
                raise ValueError(f'{Path(caminho).name}: o apelido "{apelido}" é de {donos[chave]} e de {nome}')
    return lugares


def ler_yaml(caminho):
    """YAML da missão, com herança: `base: outro.yaml` lê o outro e troca só as chaves deste.

    `percepcao` é mesclada um nível (o filho muda `detector` sem repetir `alcance` e `topicos`); as
    outras seções são trocadas inteiras. Serve às variantes do mesmo mundo (maze-primitivas.yaml).
    """
    caminho = Path(caminho).resolve()
    dados = yaml.safe_load(caminho.read_text()) or {}
    if 'base' not in dados:
        return dados
    herdado = ler_yaml(caminho.parent / dados.pop('base'))
    for chave, valor in dados.items():
        if chave == 'percepcao' and isinstance(herdado.get(chave), dict):
            valor = {**herdado[chave], **valor}
        herdado[chave] = valor
    return herdado


def carregar_config(caminho, aceitar_provisorio=False):
    caminho = Path(caminho).resolve()
    dados = ler_yaml(caminho)
    base = caminho.parent
    provisorias = [r['nome'] for r in dados['robos'] if r.get('provisorio')]
    if provisorias and not aceitar_provisorio:
        raise ValueError(f'Docas provisórias em {caminho.name}: {", ".join(provisorias)}. '
                         'Meça a pose de cada robô acoplado antes de rodar a missão.')
    robos = [Robo(r['nome'], tuple(float(v) for v in r['doca']), float(r.get('aproximacao', 0.6)))
             for r in dados['robos']]
    if len({r.nome for r in robos}) != len(robos):
        raise ValueError('Nomes de robôs repetidos na configuração')
    # Rodada com parte da frota (rodada.sh --robos robot2): preparar, vigias, coordenador e
    # percepção leem a configuração por aqui, então todos ficam com os mesmos robôs.
    if os.environ.get('ISAC_ROBOS'):
        pedidos = os.environ['ISAC_ROBOS'].split()
        # Robô sem doca própria no YAML pega a próxima de `docas_extras` (poses medidas, [x, y, yaw]).
        extras = iter(dados.get('docas_extras') or [])
        for nome in pedidos:
            if nome not in {r.nome for r in robos}:
                doca = next(extras, None)
                if doca is None:
                    raise ValueError(f'ISAC_ROBOS={pedidos}: {nome} sem doca em {caminho.name} '
                                     '(meça com scripts/pose_atual.py e liste em docas_extras)')
                robos.append(Robo(nome, tuple(float(v) for v in doca), 0.6))
        robos = [r for r in robos if r.nome in pedidos]
    return Config(
        origem=caminho,
        mapa=_resolver(base, dados['mapa']),
        pontos=_resolver(base, dados['pontos']),
        robos=robos,
        tempo=dados['tempo'],
        confirmacao=dados['confirmacao'],
        percepcao=dados['percepcao'],
        geracao=dados['geracao'],
        catalogo={str(k): str(v) for k, v in dados['catalogo'].items()},
        simulacao=dados.get('simulacao') or {},
        estrategia=dados.get('estrategia', 'gulosa'),
        acoplamento=dados.get('acoplamento') or {},
        corredor=dados.get('corredor') or {},
        areas_busca=list(dados.get('areas_busca') or []),
        ensaio=dict(dados.get('ensaio') or {}),
        lugares=carregar_lugares(_resolver(base, dados['lugares'])) if dados.get('lugares') else {},
    )
