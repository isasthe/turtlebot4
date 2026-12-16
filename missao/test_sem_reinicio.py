"""QD5: nenhum script reinicia nem desliga o robô sem `--reiniciar-robo`.

Hoje nenhum reinicia (o operador reinicia à mão, depois de coletar a evidência do B6). Se um dia alguém
acrescentar um reinício automático, este teste falha: ele deve vir atrás de `--reiniciar-robo` na mesma
linha, e a spec (QD5) e o guia precisam dizer isso. O Nav2 roda no PC e não conta.
"""
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PASTAS = ('scripts', 'missao', 'painel', 'visao')
PROIBIDO = re.compile(r'restart-app|systemctl\s+(?:restart|stop|reboot|poweroff)|\breboot\b|\bpoweroff\b|shutdown\s+-[hr]')


def linhas_de_codigo():
    for pasta in PASTAS:
        for arquivo in sorted((RAIZ / pasta).rglob('*')):
            if arquivo.suffix not in ('.sh', '.py') or arquivo.name.startswith('test_'):
                continue
            for n, linha in enumerate(arquivo.read_text(encoding='utf-8').splitlines(), 1):
                if not linha.lstrip().startswith('#'):
                    yield f'{arquivo.relative_to(RAIZ)}:{n}', linha


def test_nenhum_script_reinicia_o_robo():
    achados = [f'{onde}: {linha.strip()}' for onde, linha in linhas_de_codigo()
               if PROIBIDO.search(linha) and '--reiniciar-robo' not in linha]
    assert not achados, 'reinício do robô sem --reiniciar-robo (QD5):\n' + '\n'.join(achados)


def test_o_teste_enxerga_um_reinicio():   # sem isto, um regex quebrado passaria em silêncio
    assert PROIBIDO.search('curl -X POST http://192.168.186.2/api/restart-app')
    assert PROIBIDO.search('ssh robo sudo systemctl restart turtlebot4')
    assert not PROIBIDO.search('pkill -f "[v]isao/no_camera.py"')
