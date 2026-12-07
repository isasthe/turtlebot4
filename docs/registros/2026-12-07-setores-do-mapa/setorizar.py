"""Reagrupa os pontos gerados em setores desenhados à mão (regras por coordenada)."""
import sys, yaml
ent, sai = sys.argv[1], sys.argv[2]
d = yaml.safe_load(open(ent))
pts = [p for a in d['areas'].values() for p in a['pontos']]
def setor(x, y):
    if y > -7.8:
        return 'sala-oeste' if x < -24.6 else 'sala-leste'
    if x > -29: return 'juncao'
    if x > -39: return 'corredor-centro'
    return 'corredor-oeste'
desc = {'sala-oeste': 'sala, lado da porta (oeste da bancada central)', 'sala-leste': 'sala, leste da bancada central',
        'juncao': 'trecho largo do corredor na frente da porta da sala', 'corredor-centro': 'corredor, de x=-39 a x=-29',
        'corredor-oeste': 'corredor, fim oeste até o limite'}
areas = {}
for p in pts: areas.setdefault(setor(p[0], p[1]), []).append(p)
d['areas'] = {n: {'descricao': desc[n], 'centro': [round(sum(p[0] for p in v)/len(v), 2), round(sum(p[1] for p in v)/len(v), 2)], 'pontos': v}
              for n in desc for v in [areas.get(n, [])] if v}
d['gerado_por'] = 'logs/setores/setorizar.py (experimento)'
yaml.safe_dump(d, open(sai, 'w'), sort_keys=False, allow_unicode=True)
print(sai, {n: len(a['pontos']) for n, a in d['areas'].items()})
