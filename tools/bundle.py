#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Build the one-click bundle: vendor installer + Mongolian pack + installer script.

    python tools/bundle.py installers/AULA_F108_driver.exe [more.exe ...]

The customer downloads one zip, double-clicks one file, clicks through AULA's
own wizard, and the driver then opens in Mongolian. No second download, no
language menu to find.

The vendor installer inside the zip is AULA's original, byte for byte - the
SHA-256 is printed here and recorded in the zip so it can be checked against
AULA's own download. We add files beside it; we never modify it.

Run tools/build.py first: this reuses the text.xml it generates.
"""
import hashlib
import io
import os
import re
import shutil
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST = os.path.join(ROOT, 'dist')
BUNDLE = os.path.join(ROOT, 'dist-auto')
WORK = os.path.join(ROOT, '.work')

README = u"""{title} — Монгол хэлтэй драйвер
{rule}

НЭГ ТОВШИЛТООР СУУЛГАХ:

  "Install_Suulgah.bat" дээр хоёр товшино уу.

  Дараа нь:
    1. AULA-гийн суулгагч нээгдэнэ — Next / Install дарж дуусгана
    2. Администратор эрх асууна — Тийм гэж хариулна
    3. Дуусна

  Драйверыг нээхэд шууд МОНГОЛ хэл дээр гарна.


ЮУ ХИЙГДЭХ ВЭ:

  - AULA-гийн ЖИНХЭНЭ драйверыг суулгана (энэ zip дотор байгаа,
    өөрчлөөгүй эх файл)
  - Монгол хэлний файлыг нэмнэ (app\\Text\\mn\\text.xml)
  - Cfg.ini дотор монгол хэлийг бүртгэнэ
  - Драйверыг монголоор нээгдэхээр тохируулна

  Драйверын программ (OemDrv.exe) ОГТ өөрчлөгдөхгүй.


ХЭЛЭЭ БУЦААХ:
  Драйвер дотор Config -> Language -> English


ЭХ ФАЙЛЫН БАТАЛГАА:
  driver\\{setup}
  SHA-256: {sha}

  Энэ бол AULA-гийн албан ёсны сайтаас татсан файл, өөрчлөөгүй.
  Шалгах:  certutil -hashfile "driver\\{setup}" SHA256

Асуудал гарвал Peaklab-т хандана уу.
"""

F65_NOTE = u"""

F65 ГАР ХОЛБОГДОХГҮЙ БАЙСАН БОЛ:
  Зарим шинэ F65 гарыг AULA-гийн драйвер таньдаггүй, "Төхөөрөмжөө холбоно уу"
  гээд зогсдог. Энэ багц үүнийг засна.
  Хуучин, шинэ F65 хоёулаа ажиллана. Эхлээд гараа кабелиар холбоорой.
"""

# The launcher is a file (pack/launcher.bat): UTF-8, CRLF, no BOM. tools/qa/test_installers.ps1 checks it.
BAT = io.open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'pack', 'launcher.bat'),
              encoding='utf-8', newline='').read()


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)

    os.makedirs(BUNDLE, exist_ok=True)
    built = []

    for installer in sys.argv[1:]:
        if not os.path.isfile(installer):
            print('SKIP (not found): %s' % installer)
            continue
        model = re.sub(r'[^A-Za-z0-9]+', '_',
                       os.path.splitext(os.path.basename(installer))[0]).strip('_')

        pack = os.path.join(DIST, model)
        xml = None
        for dirpath, _d, files in os.walk(pack):
            if 'text.xml' in files and os.path.basename(dirpath) == 'mn':
                xml = os.path.join(dirpath, 'text.xml')
                break
        if not xml:
            print('== %s\n    no Mongolian pack in dist/ - run tools/build.py first, skipped' % model)
            continue

        title = model
        cfg = os.path.join(WORK, model, 'app', 'Cfg.ini')
        if os.path.isfile(cfg):
            text = open(cfg, 'rb').read().decode('utf-16')
            m = re.search(r'^Title=(.*)$', text, re.M)
            if m:
                title = m.group(1).strip()

        print('== %s  (%s)' % (model, title))

        out = os.path.join(BUNDLE, model)
        shutil.rmtree(out, ignore_errors=True)
        os.makedirs(os.path.join(out, 'driver'), exist_ok=True)
        os.makedirs(os.path.join(out, 'lang'), exist_ok=True)

        setup_name = os.path.basename(installer)
        shutil.copy(installer, os.path.join(out, 'driver', setup_name))
        shutil.copy(xml, os.path.join(out, 'lang', 'text.xml'))
        shutil.copy(os.path.join(ROOT, 'pack', 'install-auto.ps1'),
                    os.path.join(out, 'install-auto.ps1'))
        with io.open(os.path.join(out, 'Install_Suulgah.bat'), 'w',
                     encoding='utf-8', newline='') as fh:
            fh.write(BAT)

        digest = sha256(installer)
        with io.open(os.path.join(out, 'ЗААВАР.txt'), 'w',
                     encoding='utf-8-sig', newline='\r\n') as fh:
            fh.write(README.format(title=title, rule='=' * 42,
                                   setup=setup_name, sha=digest)
                     + (F65_NOTE if model == 'AULA_F65_driver' else ''))

        zip_path = os.path.join(BUNDLE, '%s_mn_auto' % model)
        shutil.make_archive(zip_path, 'zip', out)
        size = os.path.getsize(zip_path + '.zip')
        built.append((model, title, size, digest))
        print('    vendor sha256 %s' % digest[:24])
        print('    -> dist-auto/%s_mn_auto.zip  (%.1f MB)' % (model, size / 1048576.0))

    print()
    if built:
        print('Built %d one-click bundle(s):' % len(built))
        for model, title, size, _d in built:
            print('  %-26s %-26s %.1f MB' % (model, title, size / 1048576.0))
        print('\nCustomer flow: download one zip -> Install_Suulgah.bat -> click through')
        print('AULA\'s wizard -> driver opens in Mongolian.')
    else:
        print('Nothing built.')


if __name__ == '__main__':
    main()
