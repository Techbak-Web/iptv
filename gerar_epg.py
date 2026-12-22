"""Gera epg.xml.gz só com os canais que têm tvg-id no tv.m3u."""
import gzip
import io
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

# A ordem importa: se um canal existir em mais de uma fonte, vale a primeira.
FONTES = [
    "https://i.mjh.nz/PlutoTV/br.xml.gz",
    "https://epgshare01.online/epgshare01/epg_ripper_BR2.xml.gz",
    "https://epgshare01.online/epgshare01/epg_ripper_BR1.xml.gz",
    "https://iptv-epg.org/files/epg-br.xml",
    "https://raw.githubusercontent.com/limaalef/BrazilTVEPG/main/claro.xml",
    "https://epgshare01.online/epgshare01/epg_ripper_PLEX1.xml.gz",
    "https://epgshare01.online/epgshare01/epg_ripper_RO1.xml.gz",
    "https://iptv-epg.org/files/epg-ar.xml",
    "https://epgshare01.online/epgshare01/epg_ripper_BE2.xml.gz",
    "https://epgshare01.online/epgshare01/epg_ripper_CZ1.xml.gz",
    "https://epgshare01.online/epgshare01/epg_ripper_RAKUTEN1.xml.gz",
    "https://i.mjh.nz/SamsungTVPlus/all.xml.gz",
    "https://epgshare01.online/epgshare01/epg_ripper_CA2.xml.gz",
    "https://epgshare01.online/epgshare01/epg_ripper_NL1.xml.gz",
    "https://www.open-epg.com/files/brazil.xml.gz",
    "https://epgshare01.online/epgshare01/epg_ripper_UK1.xml.gz",
    "https://i.mjh.nz/PlutoTV/all.xml.gz",
]
SAIDA = "epg.xml.gz"


def horario(texto):
    texto = texto.strip()
    if len(texto) > 14:
        return datetime.strptime(texto, "%Y%m%d%H%M%S %z")
    return datetime.strptime(texto, "%Y%m%d%H%M%S").replace(tzinfo=timezone.utc)


def ler(url, procurados, inicio, fim):
    pedido = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; epg/1.0)"})
    with urllib.request.urlopen(pedido, timeout=180) as resposta:
        dados = resposta.read()
    if dados[:2] == b"\x1f\x8b":
        dados = gzip.decompress(dados)
    canais, programas, raiz = {}, {}, None
    for evento, el in ET.iterparse(io.BytesIO(dados), events=("start", "end")):
        if raiz is None:
            raiz = el
        if evento == "start" or el.tag not in ("channel", "programme"):
            continue
        if el.tag == "channel":
            if el.get("id") in procurados:
                canais[el.get("id")] = el
        elif el.get("channel") in procurados:
            try:
                if horario(el.get("stop")) > inicio and horario(el.get("start")) < fim:
                    programas.setdefault(el.get("channel"), []).append(el)
            except (TypeError, ValueError, AttributeError):
                pass
        raiz.clear()
    return canais, programas


def main():
    with open("tv.m3u", encoding="utf-8") as arquivo:
        ids = set(re.findall(r'tvg-id="([^"]+)"', arquivo.read()))
    agora = datetime.now(timezone.utc)
    inicio, fim = agora - timedelta(hours=6), agora + timedelta(days=3)
    canais, programas, faltam = {}, {}, set(ids)
    for url in FONTES:
        try:
            achados, grade = ler(url, faltam, inicio, fim)
        except Exception as erro:  # uma fonte fora do ar não pode derrubar as outras
            print(f"ERRO {url}: {erro}")
            continue
        for canal, lista in grade.items():
            programas[canal] = lista
            elemento = achados.get(canal)
            if elemento is None:
                elemento = ET.Element("channel", id=canal)
                ET.SubElement(elemento, "display-name").text = canal
            canais[canal] = elemento
        faltam -= set(grade)
        print(f"{len(grade):4} canais de {url}")

    print(f"total: {len(programas)} de {len(ids)} canais com programação")
    if len(programas) < len(ids) * 0.6:
        sys.exit("Poucos canais encontrados; o guia anterior foi mantido.")
    tv = ET.Element("tv")
    tv.extend(canais[c] for c in sorted(canais))
    for canal in sorted(programas):
        tv.extend(programas[canal])
    with gzip.open(SAIDA, "wb") as saida:
        ET.ElementTree(tv).write(saida, encoding="utf-8", xml_declaration=True)


if __name__ == "__main__":
    main()
