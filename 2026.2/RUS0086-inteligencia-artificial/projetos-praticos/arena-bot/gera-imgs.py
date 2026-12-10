from PIL import Image
from pathlib import Path
import zipfile, os

# Basta subistituir o caminho da pasta aqui, galera.
src = Path("caminho-aqui")
print("Arquivo existe:", src.exists())

img = Image.open(src).convert("RGBA")
print("Dimensões:", img.size)

# Estrutura baseada no spritesheet gerado:
# 7 colunas x 5 linhas.
W, H = img.size
cell_w = W / 7
cell_h = H / 5

names = [
    # Linha 1
    "robo_alfa.png", "robo_beta.png", "bronze.png", "prata.png",
    "ouro.png", "rubi.png", "diamante.png",
    # Linha 2
    "tile_grass.png", "tile_floor.png", "tile_wall.png", "tile_path.png",
    "tile_target.png", "tile_selected.png", "tile_blocked.png",
    # Linha 3
    "bateria_full.png", "bateria_medium.png", "bateria_low.png", "bateria_empty.png",
    "carga_full.png", "carga_medium.png", "carga_empty.png",
    # Linha 4
    "btn_play.png", "btn_pause.png", "btn_restart.png", "icon_star.png",
    "panel_bg.png", "icon_turno.png", "trophy.png",
    # Linha 5
    "icon_move.png", "icon_coletar.png", "icon_negado.png", "shadow.png",
    "logo.png", "font.png", None,
]

outdir = Path("assets")
outdir.mkdir(parents=True, exist_ok=True)

# Cortes com uma pequena margem interna para evitar linhas divisórias.
for row in range(5):
    for col in range(7):
        name = names[row * 7 + col]
        if not name:
            continue

        left = int(col * cell_w)
        top = int(row * cell_h)
        right = int((col + 1) * cell_w)
        bottom = int((row + 1) * cell_h)

        # margem de 8 px
        margin = 8
        crop = img.crop((
            left + margin,
            top + margin,
            right - margin,
            bottom - margin
        ))

        crop.save(outdir / name, "PNG")

# Cria também uma cópia do spritesheet completo para referência.
img.save(outdir / "spritesheet_completo.png", "PNG")

# Compacta tudo para facilitar a cópia para o projeto PyCharm.
zip_path = Path("arena_bot_assets.zip")
with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
    for p in sorted(outdir.glob("*.png")):
        z.write(p, arcname=p.name)

print(f"{len(list(outdir.glob('*.png')))} arquivos PNG criados em: {outdir}")
print("ZIP:", zip_path)
print("Arquivos:")
for p in sorted(outdir.glob("*.png")):
    print(" -", p.name)
