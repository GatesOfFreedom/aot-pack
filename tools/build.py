"""Собирает сайт сборки для GitHub Pages.

Запуск: python tools/build.py <папка_сайта> <адрес_сайта>
Пример: python tools/build.py _site https://user.github.io/aot-pack/

Нужен packwiz в PATH. В GitHub Actions всё делается само (см. .github/workflows).
"""
import hashlib, os, re, shutil, subprocess, sys

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
site, base = sys.argv[1], sys.argv[2].rstrip("/") + "/"
site = os.path.abspath(site)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def esc(s):
    return s.replace("\\", "\\\\").replace('"', '\\"')


if os.path.exists(site):
    shutil.rmtree(site)
shutil.copytree(os.path.join(root, "pack"), site)
open(os.path.join(site, "index.toml"), "a").close()  # packwiz нужен этот файл, даже пустой

# 1. Моды по желанию: файл кладём в optional-files/, а в mods/ — описание .pw.toml
opts = {}
with open(os.path.join(root, "tools", "optional-mods.txt"), encoding="utf-8") as f:
    for line in f:
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        prefix, default, desc = [p.strip() for p in line.split("|", 2)]
        opts[prefix.lower()] = (default.lower() in ("да", "yes", "true"), desc)

optdir = os.path.join(root, "optional")
os.makedirs(os.path.join(site, "optional-files"), exist_ok=True)
os.makedirs(os.path.join(site, "mods"), exist_ok=True)
for jar in sorted(os.listdir(optdir) if os.path.isdir(optdir) else []):
    if not jar.endswith(".jar"):
        continue
    if not re.fullmatch(r"[A-Za-z0-9._+-]+", jar):
        sys.exit(f"Плохое имя файла (только латиница, цифры, - _ .): optional/{jar}")
    default, desc = next(
        (v for k, v in opts.items() if jar.lower().startswith(k)),
        (False, "Мод по желанию."),
    )
    shutil.copy2(os.path.join(optdir, jar), os.path.join(site, "optional-files", jar))
    name = jar[:-4]
    with open(os.path.join(site, "mods", name + ".pw.toml"), "w", encoding="utf-8") as f:
        f.write(
            f'name = "{esc(name)}"\nfilename = "{esc(jar)}"\nside = "client"\n\n'
            f'[download]\nurl = "{base}optional-files/{jar}"\n'
            f'hash-format = "sha256"\nhash = "{sha256(os.path.join(optdir, jar))}"\n\n'
            f'[option]\noptional = true\ndefault = {"true" if default else "false"}\n'
            f'description = "{esc(desc)}"\n'
        )

for sub in ("mods", "resourcepacks"):
    if not os.path.isdir(os.path.join(site, sub)):
        continue
    for n in os.listdir(os.path.join(site, sub)):
        if not re.fullmatch(r"[A-Za-z0-9._+-]+", n):
            sys.exit(f"Плохое имя файла (только латиница, цифры, - _ .): pack/{sub}/{n}")

# 2. packwiz считает хэши всех файлов и пишет index.toml
subprocess.run(["packwiz", "refresh", "--build"], cwd=site, check=True)

# 3. Стартовые настройки не перезаписываем
idx = os.path.join(site, "index.toml")
with open(idx, encoding="utf-8") as f:
    text = f.read()
# options.txt и настройки из config/ кладём только если у игрока их ещё нет
n = 0
def _preserve(m):
    global n
    block = m.group(0)
    if re.search(r'^file = "(options\.txt|config/[^"]+)"$', block, re.M) and "preserve" not in block:
        n += 1
        return block.rstrip("\n") + "\npreserve = true\n"
    return block
text = re.sub(r'\[\[files\]\]\n(?:[^\[\n].*\n)*', _preserve, text)
with open(idx, "w", encoding="utf-8", newline="\n") as f:
    f.write(text)
packtoml = os.path.join(site, "pack.toml")
with open(packtoml, encoding="utf-8") as f:
    p = f.read()
p = re.sub(r'(\[index\][^\[]*?hash = ")[0-9a-f]*(")', lambda m: m.group(1) + sha256(idx) + m.group(2), p, flags=re.S)
with open(packtoml, "w", encoding="utf-8", newline="\n") as f:
    f.write(p)

# 4. Простая страничка, чтобы по адресу сайта было видно, что всё живо
with open(os.path.join(site, "index.html"), "w", encoding="utf-8") as f:
    f.write('<!DOCTYPE html><meta charset="utf-8"><title>Сборка</title>'
            f'<p>Сборка обновлена. Адрес для лаунчера: <code>{base}pack.toml</code></p>')
print("Готово:", site, "| preserve:", n)
